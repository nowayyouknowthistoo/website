"""Tests for the Vintage Finder app: every site reader against real saved pages, every way a site can fail,
posted dates, what counts as new, the database, the local page server, and full chaos runs of the whole app
with a fake internet that fails at random.

  python3 -m unittest tests.test_vintage_finder -v
  VF_SEED=3 python3 -m unittest tests.test_vintage_finder     # another random chaos run

Real pages come from data/ (saved TinyFish crawls); tests that need them are skipped when they're missing.
No test touches the real internet.
"""

import glob
import json
import os
import random
import re
import shutil
import socket
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from vintage_finder import config, dates, net, search_now, server  # noqa: E402
from vintage_finder.net import SiteError  # noqa: E402
from vintage_finder.sources import SOURCES, depop, ebay, mercari, poshmark, vinted  # noqa: E402
from vintage_finder.store import Store  # noqa: E402

SEED = int(os.environ.get("VF_SEED", "1"))
config.VINTED_ANY_GAP_SECONDS = 0  # the shared Vinted pace has its own test; elsewhere it would only slow tests down
config.PAGE_GAP_SECONDS = 0
config.BROWSER = "never"  # Chrome has its own tests (ChromeMode); elsewhere a block must stay a block
config.RETRY_AFTER_SECONDS = 0.01
FIX = ROOT / "tests/fixtures"


# ---------------------------------------------------------------- saved real pages
def _saved(match, limit=400):
    out = []
    files = glob.glob(str(ROOT / "data/**/*.txt"), recursive=True) + glob.glob(str(ROOT / "data/**/*.json"), recursive=True)
    # the hand-saved folders first (they hold the older page layouts), then the crawls
    for f in sorted(files, key=lambda f: ("/crawl" in f, f)):
        if len(out) >= limit:
            break
        try:
            d = json.load(open(f))
        except Exception:
            continue
        if isinstance(d, dict):
            for r in d.get("results") or []:
                if isinstance(r, dict) and match(r.get("url", "")) and (r.get("text") or "").lstrip().startswith("<"):
                    out.append(r)
    return out


PAGES = {}


def pages(kind):
    if kind not in PAGES:
        m = {
            "vinted": lambda u: "vinted." in u and "/catalog" in u,
            "depop": lambda u: "depop.com/search" in u,
            "poshmark": lambda u: "poshmark.com/search" in u,
            "ebay": lambda u: "ebay.com/sch" in u,
            "mercari": lambda u: "mercari.com/search" in u,
        }[kind]
        PAGES[kind] = _saved(m)
    return PAGES[kind]


def need(kind, n=1):
    got = [r for r in pages(kind) if r["text"]]
    if len(got) < n:
        raise unittest.SkipTest(f"no saved {kind} pages in data/")
    return got


# ---------------------------------------------------------------- fake internet
class Resp:
    def __init__(self, code=200, text="", url=""):
        self.status_code, self.text, self.url, self.reason = code, text, url, ""

    def json(self):
        return json.loads(self.text)


CF_PAGE = ("<html><head><title>Just a moment...</title></head><body>"
           "<script src='/cdn-cgi/challenge-platform/h/b/orchestrate/chl_page/v1'></script>cf-chl</body></html>")
DD_PAGE = "<html><body><script src='https://ct.captcha-delivery.com/c.js'></script>datadome blocked</body></html>"
EMPTY_SEARCH = "<html><head><title>Search</title></head><body><main><p>No results found</p></main></body></html>"


class FakeNet:
    """Serves saved pages, failing at random the way real sites do."""

    FAILS = ["403", "429", "404", "500", "timeout", "reset", "ssl", "challenge", "datadome", "garbage", "truncated",
             "empty", "binary"]

    def __init__(self, seed, fail_rate=0.35):
        self.rng = random.Random(seed)
        self.fail_rate = fail_rate
        self.calls = 0
        self.lock = threading.Lock()
        self.by_site = {}
        for kind in ("vinted", "depop", "poshmark", "ebay", "mercari"):
            ps = pages(kind)
            if kind == "vinted":
                for r in ps:
                    dom = re.search(r"vinted\.([a-z.]+)/", r["url"]).group(1)
                    if vinted.parse(r["text"], dom):  # some saved searches genuinely found nothing
                        self.by_site.setdefault("vinted." + dom, []).append(r["text"])
            else:
                read = {"depop": depop.parse, "poshmark": poshmark.parse, "ebay": ebay.parse, "mercari": mercari.parse}[kind]
                self.by_site[kind] = [r["text"] for r in ps[:60] if r["text"] and read(r["text"])]
        fixture = FIX / "mercari.html"
        if fixture.exists():
            self.by_site.setdefault("mercari", []).append(fixture.read_text())

    def page_for(self, url):
        """The same address always gets the same saved page (so a repeat search sees the same listings)."""
        import zlib
        m = re.search(r"vinted\.([a-z.]+)/", url)
        key = "vinted." + m.group(1) if m else next(k for k in ("depop", "poshmark", "ebay", "mercari") if k in url)
        got = self.by_site.get(key) or self.by_site.get("vinted.com") or [EMPTY_SEARCH]
        return got[zlib.crc32(url.encode()) % len(got)]

    def get(self, url, **kw):
        with self.lock:
            self.calls += 1
            roll, fail = self.rng.random(), self.rng.choice(self.FAILS)
            page = self.page_for(url) if ("/catalog" in url or "/search" in url or "/sch/" in url) else "<html>home</html>"
            if roll >= self.fail_rate and ("/api/" in url or "_rss=1" in url):  # the fallbacks: answered with
                page = self.rng.choice(["{}", '{"items": []}', page, "<rss></rss>"])  # something odd, on purpose
        if roll < self.fail_rate:
            if fail in ("403", "429", "404", "500"):
                return Resp(int(fail), "<html>error</html>", url)
            if fail == "timeout":
                raise TimeoutError("Read timed out")
            if fail == "reset":
                raise ConnectionResetError("Connection reset by peer")
            if fail == "ssl":
                import ssl
                raise ssl.SSLError("CERTIFICATE_VERIFY_FAILED")
            if fail == "challenge":
                return Resp(200, CF_PAGE, url)
            if fail == "datadome":
                return Resp(403, DD_PAGE, url)
            if fail == "garbage":
                return Resp(200, "".join(self.rng.choice("<>\"'=/ abc{}[]\\") for _ in range(5000)), url)
            if fail == "truncated":
                return Resp(200, page[: self.rng.randint(0, len(page))], url)
            if fail == "empty":
                return Resp(200, "", url)
            if fail == "binary":
                return Resp(200, bytes(self.rng.randrange(256) for _ in range(3000)).decode("latin-1"), url)
        return Resp(200, page, url)

    def post(self, url, **kw):
        return Resp(200, json.dumps({"access_token": "x", "expires_in": 7200}), url)


class FakeSession:
    def __init__(self, netw):
        self.netw = netw
        self.cookies = None

    def get(self, url, params=None, **kw):
        return self.netw.get(url, **kw)

    def post(self, url, **kw):
        return self.netw.post(url, **kw)




# ---------------------------------------------------------------- 1. readers on real pages
class Readers(unittest.TestCase):
    def check_items(self, items, site):
        ids = [i["id"] for i in items]
        self.assertEqual(len(ids), len(set(ids)), "duplicate listings")
        for it in items:
            self.assertEqual(it["site"], site)
            self.assertTrue(it["id"] and it["url"].startswith("https://"), it)
            self.assertIsInstance(it["title"], str)
            self.assertTrue(it["title"].strip(), it)
            self.assertTrue(it["price"] is None or it["price"] >= 0)

    def test_vinted_every_country(self):
        doms = {}
        for r in need("vinted"):
            dom = re.search(r"vinted\.([a-z.]+)/", r["url"]).group(1)
            cur = re.search(r"currency=([A-Z]{3})", r["url"])
            items = vinted.parse(r["text"], dom, cur.group(1) if cur else "USD")
            self.check_items(items, "vinted-" + next(k[7:] for k, v in vinted.COUNTRIES.items() if v[0] == dom))
            doms.setdefault(dom, 0)
            doms[dom] += len(items)
        self.assertEqual(set(doms) >= {"com", "co.uk", "de", "cz", "dk", "ie", "pt", "gr", "com.au"}, True, doms)
        for dom, n in doms.items():
            self.assertGreater(n, 0, f"no listings read from vinted.{dom}")

    def test_vinted_photos_prices_links(self):
        r = need("vinted")[0]
        items = vinted.parse(r["text"], "com", "USD")
        self.assertTrue(all(i["image"].startswith("https://") for i in items))
        self.assertTrue(all(i["price"] for i in items))
        self.assertTrue(all("/items/" in i["url"] for i in items))

    def test_vinted_attribute_order_doesnt_matter(self):
        r = need("vinted")[0]
        a = vinted.parse(r["text"], "com", "USD")
        moved = re.sub(r'<img alt="([^"]+)" class="([^"]*)" data-testid="([^"]+)" src="([^"]+)"',
                       r'<img src="\4" loading="lazy" data-testid="\3" class="\2" alt="\1"', r["text"])
        self.assertNotEqual(moved, r["text"])
        self.assertEqual([x["id"] for x in vinted.parse(moved, "com", "USD")], [x["id"] for x in a])

    def test_vinted_embedded_data(self):
        item = {"id": 11207751167, "title": 'Nirvana "In Utero" 1993 tee', "price": {"amount": "45.0", "currency_code": "EUR"},
                "brand_title": "Giant", "size_title": "XL", "status": "Good",
                "url": "https://www.vinted.de/items/11207751167-nirvana", "photo": {"url": "https://images1.vinted.net/x.jpeg"}}
        d = {"items": [item, dict(item, id=11207751168, title="Second")]}
        for page in (json.dumps(d), json.dumps(d, separators=(",", ":")),
                     "<script>x(" + json.dumps(json.dumps(d, separators=(",", ":"))) + ")</script>"):
            got = vinted.parse(page, "de", "EUR")
            self.assertEqual(len(got), 2)
            self.assertEqual(got[0]["title"], 'Nirvana "In Utero" 1993 tee')
            self.assertEqual(got[0]["brand"], "Giant")
            self.assertAlmostEqual(got[0]["price"], 45 / vinted.PER_USD["EUR"], places=1)

    def test_depop_new_and_old_layouts(self):
        rs = need("depop")
        layouts = {"new": 0, "old": 0}
        for r in rs:
            items = depop.parse(r["text"])
            self.check_items(items, "depop")
            if 'data-product-card="true"' in r["text"]:
                layouts["new"] += len(items)
            elif "listItem" in r["text"]:
                layouts["old"] += len(items)
        self.assertGreater(layouts["new"], 0, "Depop's Dec 2026 layout gave nothing")
        self.assertGreater(layouts["old"], 0, "Depop's older layout gave nothing")

    def test_depop_fields(self):
        r = next(r for r in need("depop") if 'data-product-card="true"' in r["text"])
        items = depop.parse(r["text"])
        self.assertTrue(all(i["image"].startswith("https://media-photos.depop.com/") for i in items))
        self.assertTrue(sum(1 for i in items if i["price"]) >= len(items) * 0.9)

    def test_poshmark(self):
        n = 0
        for r in need("poshmark")[:80]:
            items = poshmark.parse(r["text"])
            self.check_items(items, "poshmark")
            n += len(items)
        self.assertGreater(n, 100)

    def test_ebay(self):
        n = 0
        for r in need("ebay"):
            items = ebay.parse(r["text"])
            self.check_items(items, "ebay")
            n += len(items)
        self.assertGreater(n, 20)

    def test_ebay_api_reply(self):
        reply = {"itemSummaries": [
            {"itemId": "v1|1|0", "itemWebUrl": "https://www.ebay.com/itm/1?x=1", "title": "Nirvana 1993 tee",
             "price": {"value": "45.00"}, "image": {"imageUrl": "https://i.ebayimg.com/1.jpg"}},
            {"itemId": "v1|2|0", "itemWebUrl": "https://www.ebay.com/itm/2", "title": "no price"},
            {"itemId": "v1|3|0", "itemWebUrl": "https://www.ebay.com/itm/3", "title": "bad price", "price": {"value": "n/a"}},
            {"title": "missing id"}]}

        class S:
            def get(self, url, **kw):
                return Resp(200, json.dumps(reply))

            def post(self, url, **kw):
                return Resp(200, json.dumps({"access_token": "t", "expires_in": 7200}))

        os.environ["EBAY_CLIENT_ID"], os.environ["EBAY_CLIENT_SECRET"] = "a", "b"
        try:
            ebay._token.update(value=None, expires=0)
            got = ebay.search("nirvana", S())
        finally:
            del os.environ["EBAY_CLIENT_ID"], os.environ["EBAY_CLIENT_SECRET"]
        self.assertEqual([g["price"] for g in got], [45.0, None, None])

    def test_ebay_keys_file(self):
        d = tempfile.mkdtemp()
        old = os.getcwd()
        try:
            os.chdir(d)
            self.assertIsNone(ebay.keys())
            Path("ebay_keys.txt").write_text((ROOT / "mac_app/ebay_keys.txt").read_text())
            self.assertIsNone(ebay.keys(), "the comment-only template must not count as keys")
            Path("ebay_keys.txt").write_text("# comment\nMYAPPID\nMYCERT\n")
            self.assertEqual(ebay.keys(), ("MYAPPID", "MYCERT"))
        finally:
            os.chdir(old)
            shutil.rmtree(d)


# ---------------------------------------------------------------- 2. readers never crash on junk
class Junk(unittest.TestCase):
    def test_fuzz_all_readers(self):
        rng = random.Random(SEED)
        samples = []
        for kind in ("vinted", "depop", "poshmark", "ebay", "mercari"):
            samples += [(kind, r["text"]) for r in pages(kind)[:6]]
        junk = ["", " ", "<", "<<<>>>", "\x00\xff" * 50, "{\"id\": 123456789, \"title\": \"x", '<img alt="," src="',
                'data-product-card="true"' * 20, '<li class="listItem"><a href="/products/-/">$</a>',
                '<img alt="a, brand: , 1,2,3 $, x" data-testid="product-item-id-1--image--img">',
                "é😀" * 1000, "<html>" + "<div>" * 5000]
        readers = {"vinted": lambda t: vinted.parse(t, "de", "EUR"), "depop": depop.parse,
                   "poshmark": poshmark.parse, "ebay": ebay.parse, "mercari": mercari.parse,
                   "ebay-rss": ebay.parse_rss, "depop-feed": lambda t: depop.parse_api(_try_json(t))[0],
                   "vinted-api": lambda t: vinted.parse_api(_try_json(t))}
        for kind, text in samples:
            for _ in range(15):
                a, b = sorted(rng.randrange(len(text) + 1) for _ in range(2))
                for t in (text[:a], text[a:], text[:a] + text[b:], text[:a] + "".join(rng.choice('<>"=') for _ in range(50)) + text[a:]):
                    for name, read in readers.items():
                        try:
                            out = read(t)
                        except Exception as e:  # pragma: no cover - the failure we're testing for
                            self.fail(f"{name} reader crashed on damaged {kind} page: {type(e).__name__}: {e}")
                        self.assertIsInstance(out, list)
        for t in junk:
            for name, read in readers.items():
                self.assertIsInstance(read(t), list, name)



def _try_json(t):
    try:
        return json.loads(t)
    except Exception:
        return None


# ---------------------------------------------------------------- 1b. the saved fixture pages (always present)
class Fixtures(unittest.TestCase):
    def test_each_site_reads_its_page(self):
        got = {
            "vinted": vinted.parse((FIX / "vinted.html").read_text(), "de", "EUR"),
            "depop": depop.parse((FIX / "depop.html").read_text()),
            "poshmark": poshmark.parse((FIX / "poshmark.html").read_text()),
            "mercari": mercari.parse((FIX / "mercari.html").read_text()),
        }
        for site, items in got.items():
            self.assertGreaterEqual(len(items), 15, site)
            self.assertTrue(all(i["url"].startswith("https://") and i["image"].startswith("https://") for i in items), site)
            self.assertGreater(sum(1 for i in items if i["price"]), len(items) * 0.9, site)
        m = got["mercari"][0]
        self.assertTrue(m["id"].startswith("m") and m["url"] == f"https://www.mercari.com/us/item/{m['id']}/")
        self.assertIn("width=480", m["image"])
        v = got["vinted"][0]
        self.assertEqual((v["site"], v["currency"]), ("vinted-de", "EUR"))
        self.assertAlmostEqual(v["price"], v["local_price"] / vinted.PER_USD["EUR"], places=1)

    def test_posted_dates(self):
        now = time.time()
        for site, items in (("poshmark", poshmark.parse((FIX / "poshmark.html").read_text())),
                            ("mercari", mercari.parse((FIX / "mercari.html").read_text()))):
            for it in items:
                dates.stamp(it)
                self.assertEqual(it["posted_est"], 0, site)
                self.assertTrue(1.2e9 < it["posted_at"] <= now + 60, (site, it["posted_at"]))
        # Poshmark's id is the posting time: 6b2976c1... = 2026-12-21 18:58:09 UTC
        it = dates.stamp({"site": "poshmark", "id": "6b2976c1cbbea59057c0cbf8"})
        self.assertEqual(it["posted_at"], 1797879489.0)
        # eBay's API date
        it = dates.stamp({"site": "ebay", "id": "v1|1|0", "listed_at": "2026-12-20T10:00:00.000Z"})
        self.assertEqual(it["posted_at"], 1797760800.0)
        # Vinted / Depop: estimated from the number, newer number = newer time
        anchors = {"vinted": [11_289_418_422, now, 10e6], "depop": [5_550_005_523, now, 8.5e6]}
        a = dates.stamp({"site": "vinted-de", "id": "11289418422"}, anchors)
        b = dates.stamp({"site": "vinted-de", "id": str(11_289_418_422 - 10_000_000)}, anchors)
        self.assertEqual(a["posted_est"], 1)
        self.assertAlmostEqual(a["posted_at"] - b["posted_at"], 86400, delta=5)
        self.assertGreater(a["order"], b["order"])
        self.assertIsNone(dates.stamp({"site": "vinted-de", "id": "100"}, anchors)["posted_at"], "too far back to guess")
        d = dates.stamp({"site": "depop", "id": "x", "image": "https://media-photos.depop.com/b1/1/5541505523_ab/P0.jpg"}, anchors)
        self.assertAlmostEqual(now - d["posted_at"], 86400, delta=5)
        # nonsense never crashes and never claims a date
        for bad in ({}, {"site": "ebay"}, {"site": "poshmark", "id": None}, {"site": "vinted-us", "id": "abc"},
                    {"site": "ebay", "id": "1", "listed_at": "yesterday"}, {"site": "mercari", "updated_at": "x"},
                    {"site": "depop", "image": None}, {"site": "poshmark", "id": "ffffffffffffffffffffffff"}):
            self.assertIsNone(dates.stamp(dict(bad))["posted_at"], bad)

    def test_learning_the_pace(self):
        anchors = {"vinted": [1000, 0.0, 100.0]}
        dates.learn("vinted", [900], anchors, now=86400)  # behind the estimate: nothing to learn
        self.assertEqual(anchors["vinted"], [1000, 0.0, 100.0])
        dates.learn("vinted", [5_000_000], anchors, now=86400)
        self.assertEqual(anchors["vinted"][:2], [5_000_000, 86400])
        self.assertEqual(anchors["vinted"][2], 4_999_000.0)
        dates.learn("vinted", [5_000_000 + 10**12], anchors, now=86400 * 3)
        self.assertEqual(anchors["vinted"][2], 40e6, "pace is kept within sensible limits")
        dates.learn("vinted", [], anchors)
        dates.learn("nothing", [1], anchors)

    def test_depop_feed(self):
        feed = {"products": [
            {"id": 501, "slug": "seller-vintage-nirvana-tee-ab12", "price": {"price_amount": "60.00", "discounted_price_amount": "45.00",
             "currency_name": "USD"}, "pictures": [{"formats": {"P0": {"url": "https://media-photos.depop.com/b1/1/5550000001_x/P0.jpg"}}}],
             "sizes": [{"name": "L"}], "brand_name": "Giant", "date_created": "2026-12-21T09:00:00Z"},
            {"slug": "other-sade-1993-tour-shirt", "price": {"priceAmount": 30}, "preview": {"150": "https://media-photos.depop.com/b1/2/5549000000_y/P0.jpg"}},
            {"id": 3}, "junk", None],
            "meta": {"cursor": "abc", "hasMore": True}}
        items, cursor = depop.parse_api(feed)
        self.assertEqual(cursor, "abc")
        self.assertEqual([(i["price"], i["was"]) for i in items], [(45.0, 60.0), (30.0, None)])
        self.assertEqual(items[0]["size"], "L")
        self.assertEqual(items[0]["title"], "vintage nirvana tee")
        self.assertEqual(dates.stamp(items[0])["posted_at"], 1797843600.0)
        self.assertEqual(dates.stamp(items[1])["order"], 5549000000)
        self.assertEqual(depop.parse_api({"products": [], "meta": {"cursor": "z", "hasMore": False}}), ([], None))
        for bad in (None, [], "x", {"products": "x"}, {"products": [{"slug": 5}]}):
            depop.parse_api(bad)

    def test_depop_pages_with_the_feed(self):
        calls = []

        class S:
            def get(self, url, params=None, **kw):
                calls.append((url, dict(params or {})))
                cur = (params or {}).get("cursor")
                if cur == "c2":
                    return Resp(200, json.dumps({"products": [{"slug": "a-last-1111"}]}))
                return Resp(200, json.dumps({"products": [{"slug": f"a-item-{i:04x}"} for i in range(20)],
                                             "meta": {"cursor": "c2", "hasMore": True}}))
        state = {}
        self.assertEqual(len(depop.search("nirvana", S(), 1, state)), 20)
        self.assertEqual(len(depop.search("nirvana", S(), 2, state)), 1)
        self.assertEqual(depop.search("nirvana", S(), 3, state), [], "no cursor left: stop")
        self.assertEqual([c[1].get("cursor") for c in calls], [None, "c2"])
        self.assertEqual(calls[0][1]["sort"], "newlyListed")

    def test_depop_falls_back_to_search_page(self):
        page = (FIX / "depop.html").read_text()
        for feed in (Resp(403, "blocked"), Resp(200, "<html>not json</html>"), Resp(200, '{"products": []}'),
                     TimeoutError("slow")):
            class S:
                def get(self, url, params=None, f=feed, **kw):
                    if "webapi" in url:
                        if isinstance(f, Exception):
                            raise f
                        return f
                    return Resp(200, page)
            got = depop.search("nirvana", S(), 1, {})
            self.assertGreater(len(got), 15, feed)

    def test_vinted_api_fallback(self):
        api = {"items": [{"id": 11289418500, "title": "Nirvana 1993 tee", "price": {"amount": "40.0", "currency_code": "EUR"},
                          "brand_title": "Giant", "size_title": "XL", "status": "Good", "url": "https://www.vinted.de/items/11289418500-x",
                          "photo": {"url": "https://images1.vinted.net/a.jpg", "high_resolution": {"timestamp": 1797880000}}},
                         {"id": 2, "title": "odd price", "price": "12.5", "currency": "EUR"}, {"title": "no id"}, "x"]}
        seen = []

        class S:
            _vinted_ready = True

            def get(self, url, **kw):
                seen.append(url)
                return Resp(200, json.dumps(api)) if "/api/v2/" in url else Resp(200, CF_PAGE)
        got = vinted.search("nirvana", S(), "vinted-de")
        self.assertEqual([g["id"] for g in got], ["11289418500", "2"])
        self.assertEqual(got[0]["photo_at"], 1797880000)
        self.assertEqual(dates.stamp(got[0])["posted_est"], 0, "the photo time is exact")
        self.assertEqual(got[1]["local_price"], 12.5)
        self.assertIn("order=newest_first", seen[-1])

        class Both:  # page and API both blocked: says blocked (so the page shows why)
            _vinted_ready = True

            def get(self, url, **kw):
                return Resp(403, "no")
        with self.assertRaises(SiteError) as cm:
            vinted.search("nirvana", Both(), "vinted-de")
        self.assertTrue(cm.exception.blocked)

    def test_ebay_rss_fallback(self):
        rss = """<?xml version="1.0"?><rss><channel>
          <item><title><![CDATA[Vintage 1992 Nirvana Nevermind Tee]]></title><link>https://www.ebay.com/itm/Vintage-Nirvana/256123456789?hash=x</link>
          <pubDate>Mon, 21 Dec 2026 10:00:00 GMT</pubDate><description><![CDATA[<img src="https://i.ebayimg.com/x.jpg"> $45.00]]></description></item>
          <item><title>no link</title></item>
          <item><title>Second</title><link>https://www.ebay.com/itm/256123456790</link><pubDate>garbage</pubDate></item>
        </channel></rss>"""

        class S:
            def get(self, url, **kw):
                return Resp(200, rss) if "_rss=1" in url else Resp(200, CF_PAGE)
        got = ebay.search("nirvana", S())
        self.assertEqual([(g["id"], g["price"]) for g in got], [("256123456789", 45.0), ("256123456790", None)])
        self.assertEqual(dates.stamp(got[0])["posted_at"], 1797847200.0)
        self.assertIsNone(dates.stamp(got[1])["posted_at"])
        self.assertEqual(got[0]["image"], "https://i.ebayimg.com/x.jpg")


# ---------------------------------------------------------------- 3. what each site failure turns into
class Failures(unittest.TestCase):
    def one(self, code, text, fn):
        class S:
            _vinted_ready = True

            def get(self, url, **kw):
                return Resp(code, text, url)
        return fn(S())

    def test_status_codes(self):
        searches = {"vinted": lambda s: vinted.search("x", s, "vinted-uk"), "depop": lambda s: depop.search("x", s),
                    "poshmark": lambda s: poshmark.search("x", s), "ebay": lambda s: ebay.search("x", s),
                    "mercari": lambda s: mercari.search("x", s)}
        for name, fn in searches.items():
            for code, blocked in ((403, True), (429, True), (404, False), (500, False), (503, False)):
                with self.assertRaises(SiteError, msg=f"{name} {code}") as cm:
                    self.one(code, "<html></html>", fn)
                self.assertEqual(cm.exception.blocked, blocked, f"{name} {code}")
            for page in (CF_PAGE, DD_PAGE):
                with self.assertRaises(SiteError, msg=name) as cm:
                    self.one(200, page, fn)
                self.assertTrue(cm.exception.blocked)
            self.assertEqual(self.one(200, EMPTY_SEARCH, fn), [], f"{name}: a real empty search is not an error")
            self.assertEqual(self.one(200, "", fn), [], name)

    def test_vinted_homepage_failure(self):
        class S:
            def get(self, url, **kw):
                return Resp(403, "", url) if url.endswith(".com/") else Resp(200, EMPTY_SEARCH, url)
        with self.assertRaises(SiteError) as cm:
            vinted.search("x", S(), "vinted-us")
        self.assertTrue(cm.exception.blocked)

    def test_vinted_countries_and_urls(self):
        seen = []

        class S:
            def get(self, url, **kw):
                seen.append(url)
                return Resp(200, EMPTY_SEARCH, url)
        for loop in vinted.COUNTRIES:
            vinted.search("nirvana 1994", S(), loop)
        for loop, (dom, _, cur) in vinted.COUNTRIES.items():
            self.assertTrue(any(f"vinted.{dom}/catalog?" in u and f"currency={cur}" in u and "newest_first" in u
                                for u in seen), loop)
        self.assertEqual(set(config.VINTED), {"us", "uk", "de", "cz", "dk", "ie", "pt", "gr", "au"})

    def test_too_many_requests_is_retried_once(self):
        calls = []

        def src(q, s, page=1, state=None):
            calls.append(1)
            if len(calls) == 1:
                raise SiteError("Test said 429 (too many requests)", blocked=True)
            return [{"site": "ebay", "id": "1", "url": "https://x/1", "title": "Nirvana tee"}]
        SOURCES["test-429"] = src
        try:
            self.assertEqual(len(search_now._fetch("test-429", "q", None, 1, {})), 1)
            calls.clear()
            SOURCES["test-429"] = lambda q, s, page=1, state=None: (_ for _ in ()).throw(SiteError("said 429", True))
            with self.assertRaises(SiteError):
                search_now._fetch("test-429", "q", None, 1, {})
        finally:
            del SOURCES["test-429"]

    def test_every_kind_of_crash_is_reported_not_raised(self):
        st = Store(":memory:")
        for exc in (TimeoutError("t"), ConnectionResetError("r"), OSError("o"), ValueError("v"), KeyError("k"),
                    UnicodeDecodeError("utf-8", b"\xff", 0, 1, "bad"), RuntimeError("x"), SiteError("blocked", True),
                    SiteError("404"), MemoryError()):
            def boom(q, s, page=1, state=None, e=exc):
                raise e
            SOURCES["boom"] = boom
            old = config.SITES
            config.SITES = ["boom"]
            try:
                snap = search_now.search("nirvana", st, timeout=20)
            finally:
                del SOURCES["boom"]
                config.SITES = old
            self.assertTrue(snap["done"])
            self.assertEqual(snap["sites"]["boom"]["state"], "error", exc)
            self.assertTrue(snap["sites"]["boom"]["error"], exc)


# ---------------------------------------------------------------- 4. database: all-time lists and what's new
def L(site, i, title="Vintage Nirvana tee", **kw):
    return {"site": site, "id": str(i), "url": f"https://x/{site}/{i}", "title": title, "price": 30, **kw}


class Database(unittest.TestCase):
    def run_search(self, st, q, pages, at=None):
        at = at or time.time()
        ctx = st.start_search(q)
        rows = []
        for site, items in pages.items():
            rows += st.save_page(q, site, items, ctx, at)
        st.finish_search(q, q, "quick", len(rows), sum(r["new"] for r in rows), at)
        return {r["key"]: r["new"] for r in rows}

    def test_first_search_only_recent_posts_are_new(self):
        st = Store(":memory:")
        now = time.time()
        oid = lambda t: format(int(t), "08x") + "0" * 16  # a Poshmark id posted at t
        got = self.run_search(st, "Nirvana", {"poshmark": [L("poshmark", oid(now - 3600)), L("poshmark", oid(now - 30 * 86400))],
                                              "ebay": [L("ebay", 5)]})
        self.assertEqual(got, {f"poshmark:{oid(now - 3600)}": 1, f"poshmark:{oid(now - 30 * 86400)}": 0, "ebay:5": 0})

    def test_repeat_search_old_listings_dug_up_are_not_new(self):
        st = Store(":memory:")
        self.run_search(st, "sade", {"vinted-de": [L("vinted-de", 1000), L("vinted-de", 990)]})
        # next time: one newly posted (bigger number), plus older ones from deeper pages and the same ones again
        got = self.run_search(st, "SADE ", {"vinted-de": [L("vinted-de", 1010), L("vinted-de", 1000), L("vinted-de", 500),
                                                          L("vinted-de", 400)]})
        self.assertEqual(got, {"vinted:1010": 1, "vinted:1000": 0, "vinted:500": 0, "vinted:400": 0})
        res = st.results("sade")
        self.assertEqual(len(res["listings"]), 5, "all-time: everything ever found")
        self.assertEqual({r["key"] for r in res["listings"] if r["new"]}, {"vinted:1010"})
        self.assertEqual(st.searches()[0]["total"], 5)
        # a search that finds nothing new
        got = self.run_search(st, "sade", {"vinted-de": [L("vinted-de", 1010)]})
        self.assertEqual(got, {"vinted:1010": 0})
        self.assertEqual([r for r in st.results("sade")["listings"] if r["new"]], [])

    def test_same_listing_on_two_vinted_countries_counts_once(self):
        st = Store(":memory:")
        self.run_search(st, "hole", {"vinted-de": [L("vinted-de", 100)], "vinted-ie": [L("vinted-ie", 100)]})
        at = time.time() + 1
        ctx = st.start_search("hole")
        a = st.save_page("hole", "vinted-de", [L("vinted-de", 200)], ctx, at)
        b = st.save_page("hole", "vinted-ie", [L("vinted-ie", 200)], ctx, at)
        self.assertEqual((a[0]["new"], b[0]["new"]), (1, 1), "same listing, same search: new on both")
        self.assertEqual(len(st.results("hole")["listings"]), 2)
        self.assertEqual(st.db.execute("select site from items where key='vinted:200'").fetchone()[0], "vinted-de")

    def test_no_clue_about_age_new_to_the_search(self):
        st = Store(":memory:")
        self.run_search(st, "ride", {"mercari": [L("mercari", "m1", updated_at=time.time() - 9e5)]})
        got = self.run_search(st, "ride", {"mercari": [L("mercari", "m2"), L("mercari", "m1", updated_at=time.time() - 9e5)]})
        self.assertEqual(got, {"mercari:m2": 1, "mercari:m1": 0})

    def test_everything_kept_not_just_shirts_and_bad_rows_skipped(self):
        st = Store(":memory:")
        self.run_search(st, "nirvana", {"ebay": [L("ebay", 1, "Nirvana poster 1991"), L("ebay", 2, "Vintage 1994 Fugazi tee"),
                                                 {"site": "ebay", "id": "", "url": "u"}, {"site": "ebay", "id": "3"},
                                                 L("ebay", 4, price="free"), L("ebay", 5, title=None)]})
        rows = st.results("nirvana")["listings"]
        self.assertEqual(sorted(r["key"] for r in rows), ["ebay:1", "ebay:2", "ebay:4", "ebay:5"])
        self.assertEqual({r["key"]: r["clothing"] for r in rows}["ebay:1"], 0)
        self.assertIsNone({r["key"]: r["price"] for r in rows}["ebay:4"])

    def test_forget_and_reopen(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "vf.sqlite")
        st = Store(p)
        self.run_search(st, "l7", {"ebay": [L("ebay", 1)]})
        st.db.close()
        st = Store(p)
        self.assertEqual(len(st.results("l7")["listings"]), 1)
        st.forget("L7")
        self.assertEqual(st.results("l7"), {"search": None, "listings": []})
        self.assertEqual(st.searches(), [])
        self.assertEqual(st.counts()["total"], 1, "the listing itself stays in Everything")
        st.db.close()
        shutil.rmtree(d)

    def test_damaged_database_is_set_aside(self):
        d = tempfile.mkdtemp()
        p = Path(d) / "vf.sqlite"
        p.write_bytes(b"this is not a database" * 100)
        st = Store(str(p))
        self.assertEqual(st.counts()["total"], 0)
        self.assertTrue(list(Path(d).glob("vf.sqlite.damaged-*")))
        shutil.rmtree(d)

    def test_old_database_from_the_background_version(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "vf.sqlite")
        db = sqlite3.connect(p)
        db.executescript("create table listings (key text primary key, site text, url text, baseline int);"
                         "insert into listings values ('ebay:1', 'ebay', 'u', 1);")
        db.commit()
        db.close()
        st = Store(p)
        self.run_search(st, "x", {"ebay": [L("ebay", 9)]})
        self.assertEqual(len(st.results("x")["listings"]), 1)
        shutil.rmtree(d)

    def test_learned_pace_survives_restart(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "vf.sqlite")
        keep = [list(a) for a in dates.ANCHORS.values()]
        try:
            st = Store(p)
            dates.ANCHORS["vinted"][:] = [dates.ANCHORS["vinted"][0] + 10**9, time.time(), 12e6]
            self.run_search(st, "x", {"ebay": [L("ebay", 1)]})
            want = list(dates.ANCHORS["vinted"])
            dates.ANCHORS["vinted"][:] = keep[0]
            Store(p)
            self.assertEqual(dates.ANCHORS["vinted"], want)
        finally:
            for a, k in zip(dates.ANCHORS.values(), keep):
                a[:] = k
            shutil.rmtree(d)


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def http(url, data=None, raw=None, headers=None, timeout=10):
    req = urllib.request.Request(url, data=raw if raw is not None else (json.dumps(data).encode() if data is not None else None),
                                 headers=headers or {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def wait_for(fn, secs=20):
    end = time.time() + secs
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:
            pass
        time.sleep(0.3)
    return False


def Server_up(base):
    try:
        return http(base + "/api/hello")[0] == 200
    except Exception:
        return False


def fake_sessions(netw):
    """Point every site at the fake internet."""
    search_now._sessions.clear()
    old = search_now.session
    search_now.session = lambda: FakeSession(netw)
    return old


# ---------------------------------------------------------------- 5. the page's server
class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp()
        cls.old_debug = config.DEBUG_DIR
        config.DEBUG_DIR = str(Path(cls.dir) / "debug")
        cls.store = Store(str(Path(cls.dir) / "vf.sqlite"))
        cls.port = free_port()
        cls.srv = server.make_server(cls.store, cls.port)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.netw = FakeNet(SEED, fail_rate=0.0)
        cls.old_session = fake_sessions(cls.netw)

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        search_now.session = cls.old_session
        search_now._sessions.clear()
        config.DEBUG_DIR = cls.old_debug
        shutil.rmtree(cls.dir)

    def job(self, body, path="/api/search"):
        code, b = http(self.base + path, body)
        self.assertEqual(code, 200, b)
        jid = json.loads(b)["id"]
        rows, start = [], 0
        for _ in range(600):
            j = json.loads(http(f"{self.base}/api/job?id={jid}&from={start}")[1])
            rows += j["rows"]
            start = j["total"]
            if j["done"]:
                return j, rows
            time.sleep(0.05)
        self.fail("search never finished")

    def test_page_and_errors(self):
        code, body = http(self.base + "/")
        self.assertEqual(code, 200)
        self.assertIn(b"Vintage Finder", body)
        hello = json.loads(http(self.base + "/api/hello")[1])
        self.assertEqual(hello["app"], "vintage_finder")
        self.assertEqual(len([s for s in hello["sites"] if s.startswith("vinted-")]), 9)
        self.assertIn("mercari", hello["sites"])
        self.assertEqual(http(self.base + "/nope")[0], 404)
        self.assertEqual(http(self.base + "/../../etc/passwd")[0], 404)
        self.assertEqual(http(self.base + "/api/job?id=nope")[0], 404)
        self.assertEqual(http(self.base + "/api/search", {"q": "   "})[0], 400)
        for raw in (b"not json", b"[1,2]", b'"str"', b"null"):
            self.assertEqual(http(self.base + "/api/search", raw=raw)[0], 400, raw)
        self.assertEqual(http(self.base + "/api/other", {})[0], 404)
        self.assertEqual(http(self.base + "/api/results?q=")[0], 200)
        self.assertEqual(http(self.base + "/api/job?id=1&from=abc")[0] in (200, 404), True)

    def test_search_streams_saves_and_marks_new(self):
        j, rows = self.job({"q": "nirvana", "depth": "quick"})
        self.assertEqual(set(j["sites"]), set(search_now.sites_for()))
        self.assertTrue(all(s["state"] == "done" for s in j["sites"].values()), j["sites"])
        self.assertGreater(len(rows), 100)
        self.assertEqual(len(rows), len({r["key"] for r in rows}), "streamed rows are not repeated")
        self.assertTrue(all(s["found"] > 0 for k, s in j["sites"].items() if k != "ebay"), j["sites"])
        saved = json.loads(http(self.base + "/api/results?q=Nirvana")[1])
        self.assertEqual(len(saved["listings"]), len(rows))
        self.assertEqual(saved["search"]["runs"], 1)
        past = json.loads(http(self.base + "/api/searches")[1])["searches"]
        self.assertEqual(past[0]["q"], "nirvana")
        # the same saved pages again: nothing is newly posted
        j2, rows2 = self.job({"q": "nirvana", "depth": "quick"})
        self.assertEqual(j2["new"], 0, [r["key"] for r in rows2 if r["new"]][:5])
        self.assertGreater(len(json.loads(http(self.base + "/api/everything")[1])["listings"]), 100)
        self.assertEqual(http(self.base + "/api/forget", {"q": "nirvana"})[0], 200)
        self.assertEqual(json.loads(http(self.base + "/api/results?q=nirvana")[1])["listings"], [])

    def test_only_chosen_sites(self):
        j, rows = self.job({"q": "sade", "sites": ["vinted-uk", "depop"]})
        self.assertEqual(set(j["sites"]), {"vinted-uk", "depop"})
        j, rows = self.job({"q": "sade", "sites": ["vinted"]})
        self.assertEqual(len(j["sites"]), 9)
        self.assertEqual(set(search_now.sites_for(["nonsense"])), set())

    def test_site_test_button(self):
        j, rows = self.job({"q": "nirvana"}, "/api/test")
        self.assertTrue(j["done"])
        self.assertEqual(len(j["sites"]), len(search_now.sites_for()))
        self.assertEqual(json.loads(http(self.base + "/api/searches")[1])["searches"] and
                         [s for s in json.loads(http(self.base + "/api/searches")[1])["searches"] if s["q"] == "nirvana shirt"], [],
                         "a site test saves nothing")


# ---------------------------------------------------------------- 6. the whole app, with a flaky fake internet
class ChaosRun(unittest.TestCase):
    def test_full_searches_under_failures(self):
        old = fake_sessions(FakeNet(SEED, fail_rate=0.35))
        d = tempfile.mkdtemp()
        old_debug, config.DEBUG_DIR = config.DEBUG_DIR, os.path.join(d, "debug")
        try:
            st = Store(os.path.join(d, "vf.sqlite"))
            for i, q in enumerate(["nirvana", "sade tour", "soundgarden 1994", "nirvana", "kurt cobain"]):
                snap = search_now.search(q, st, depth=["quick", "deep", "max"][i % 3], timeout=120)
                self.assertTrue(snap["done"], q)
                for site, s in snap["sites"].items():
                    self.assertIn(s["state"], ("done", "error"), (q, site, s))
                    if s["state"] == "error":
                        self.assertTrue(s["error"], (q, site))
                total = len(st.results(q)["listings"])
                self.assertGreaterEqual(total, snap["total"])
            self.assertGreater(st.counts()["total"], 100)
            self.assertTrue(list(Path(config.DEBUG_DIR).glob("*.html")), "failures save what the site sent")
            for f in Path(config.DEBUG_DIR).glob("*.html"):
                self.assertTrue(f.read_text().startswith("<!-- http"), f)
        finally:
            search_now.session = old
            search_now._sessions.clear()
            config.DEBUG_DIR = old_debug
            shutil.rmtree(d)

    def test_slow_site_doesnt_hold_up_the_others(self):
        def slow(q, s, page=1, state=None):
            time.sleep(5)
            return []
        SOURCES["slow"] = slow
        SOURCES["fast"] = lambda q, s, page=1, state=None: [L("ebay", 1)] if page == 1 else []
        old, old_secs = config.SITES, config.SEARCH_SECONDS
        config.SITES, config.SEARCH_SECONDS = ["slow", "fast"], 2
        try:
            t = time.time()
            job = search_now.start("x", Store(":memory:"))
            self.assertTrue(wait_for(lambda: job.sites["fast"]["state"] == "done", 3))
            self.assertLess(time.time() - t, 2)
            self.assertTrue(wait_for(lambda: job.done, 5))
            self.assertEqual(job.sites["slow"]["state"], "error")
            self.assertIn("too slow", job.sites["slow"]["error"])
        finally:
            del SOURCES["slow"], SOURCES["fast"]
            config.SITES, config.SEARCH_SECONDS = old, old_secs

    def test_repeat_search_stops_paging_at_known_listings(self):
        pages_read = []

        def src(q, s, page=1, state=None):
            pages_read.append(page)
            top = 10_000 - (page - 1) * 50
            return [L("vinted-uk", top - i) for i in range(50)]
        SOURCES["vinted-uk"], keep = src, SOURCES["vinted-uk"]
        old = config.SITES, config.VINTED
        config.SITES, config.VINTED = ["vinted"], ["uk"]
        try:
            st = Store(":memory:")
            search_now.search("hole", st, depth="deep")
            self.assertEqual(pages_read, list(range(1, config.PAGES["deep"]["vinted"] + 1)))
            pages_read.clear()
            snap = search_now.search("hole", st, depth="deep")
            self.assertEqual(pages_read, [1], "page 1 held nothing newer than last time: stop")
            self.assertEqual(snap["new"], 0)
            pages_read.clear()
            search_now.search("hole", st, depth="max")
            self.assertEqual(len(pages_read), config.PAGES["max"]["vinted"], "Everything always digs all the way")
        finally:
            SOURCES["vinted-uk"] = keep
            config.SITES, config.VINTED = old

    def test_vinted_countries_share_one_pace(self):
        old = config.VINTED_ANY_GAP_SECONDS
        config.VINTED_ANY_GAP_SECONDS = 0.2
        times = []

        class S:
            _vinted_ready = True

            def get(self, url, **kw):
                times.append(time.time())
                return Resp(200, EMPTY_SEARCH)
        try:
            ts = [threading.Thread(target=vinted.search, args=("x", S(), loop)) for loop in list(vinted.COUNTRIES)[:5]]
            [t.start() for t in ts]
            [t.join() for t in ts]
        finally:
            config.VINTED_ANY_GAP_SECONDS = old
        times.sort()
        gaps = [b - a for a, b in zip(times, times[1:])]
        self.assertTrue(all(g >= 0.18 for g in gaps), gaps)


# ---------------------------------------------------------------- 6b. blocked sites go through a real Chrome
CHROME_BIN = os.environ.get("VF_CHROME") or next(iter(glob.glob("/opt/pw-browsers/chromium-*/chrome-linux64/chrome")), "")


class ChromeMode(unittest.TestCase):
    """A local pretend site: its pages answer 403 with a "Just a moment" check that passes itself after a second
    (like Cloudflare's), unless the visitor already passed it; it also has a JSON feed."""

    @classmethod
    def setUpClass(cls):
        from vintage_finder import browser
        if not browser.available() or not CHROME_BIN:
            raise unittest.SkipTest("Playwright for Python or a Chrome to drive isn't installed here")
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        cls.vinted = (FIX / "vinted.html").read_text().split("\n", 1)[1]
        cls.image_hits = 0

        class Site(BaseHTTPRequestHandler):
            def do_GET(self):
                passed = "passed=1" in (self.headers.get("Cookie") or "")
                if self.path.startswith("/img"):
                    cls.image_hits += 1
                    body, code, kind = "x", 200, "image/png"
                elif self.path.startswith("/withimg"):
                    body, code, kind = '<html><title>ok</title><img src="/img1.png"><img src="/img2.png"></html>', 200, "text/html"
                elif self.path.startswith("/picky"):  # never lets a windowless Chrome through
                    hidden = "Headless" in (self.headers.get("User-Agent") or "")
                    body = "<title>Just a moment...</title>cf-chl" if hidden else cls.vinted
                    code, kind = (403 if hidden else 200), "text/html"
                elif self.path.startswith("/feed"):
                    body, code, kind = (json.dumps({"ok": passed}), 200 if passed else 403, "application/json")
                elif passed:
                    body, code, kind = (cls.vinted if "catalog" in self.path else "<html><body>home</body></html>"), 200, "text/html"
                else:
                    body = ("<html><head><title>Just a moment...</title></head><body>cf-chl checking"
                            "<script>setTimeout(()=>{document.cookie='passed=1; path=/'; location.reload()}, 1200)</script></body></html>")
                    code, kind = 403, "text/html"
                self.send_response(code)
                self.send_header("Content-Type", kind)
                self.end_headers()
                self.wfile.write(body.encode())

            def log_message(self, *a):
                pass
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), Site)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        cls.dir = tempfile.mkdtemp()
        cls.keep = (config.BROWSER, config.BROWSER_PROFILE, config.CHROME_SITES_PATH, os.environ.get("VF_CHROME"),
                    os.environ.get("VF_HEADLESS"))
        config.BROWSER, config.BROWSER_PROFILE = "auto", os.path.join(cls.dir, "profile")
        config.CHROME_SITES_PATH = os.path.join(cls.dir, "chrome_sites.json")
        cls.keep_debug, config.DEBUG_DIR = config.DEBUG_DIR, os.path.join(cls.dir, "debug")
        os.environ["VF_CHROME"], os.environ["VF_HEADLESS"] = CHROME_BIN, "1"

    @classmethod
    def tearDownClass(cls):
        from vintage_finder import browser
        browser.CHROME.close()
        cls.srv.shutdown()
        config.BROWSER, config.BROWSER_PROFILE, config.CHROME_SITES_PATH = cls.keep[:3]
        config.DEBUG_DIR = cls.keep_debug
        for k, v in (("VF_CHROME", cls.keep[3]), ("VF_HEADLESS", cls.keep[4])):
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(cls.dir, ignore_errors=True)

    def test_1_check_passes_and_page_reads(self):
        from vintage_finder import browser
        r = browser.BrowserSession().get(self.base + "/catalog", params={"search_text": "nirvana"})
        self.assertEqual(r.status_code, 200)
        items = vinted.parse(r.text, "de", "EUR")
        self.assertGreater(len(items), 50, "the page Chrome ended on is the real results page")

    def test_1b_skips_photos(self):
        from vintage_finder import browser
        r = browser.BrowserSession().get(self.base + "/withimg")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.image_hits, 0, "Chrome shouldn't download photos")

    def test_2_feed_from_inside_the_site(self):
        from vintage_finder import browser
        r = browser.CHROME.get(self.base + "/feed?x=1", origin=self.base)
        self.assertEqual((r.status_code, r.json()), (200, {"ok": True}))

    def test_3_search_switches_a_blocked_site_to_chrome(self):
        from vintage_finder import browser
        base = self.base

        def site(q, s, page=1, state=None):
            r = s.get(base + f"/catalog?search_text={q}&page={page}")
            SiteError.check(r, "Pretend")
            return vinted.parse(r.text, "de", "EUR") if page == 1 else []

        class Blocked:  # the quick way: always blocked
            def get(self, url, **kw):
                return Resp(403, "<title>Just a moment...</title>", url)
        SOURCES["vinted-de"], keep = site, SOURCES["vinted-de"]
        old = (config.SITES, config.VINTED, search_now.session)
        config.SITES, config.VINTED, search_now.session = ["vinted"], ["de"], lambda: Blocked()
        search_now._sessions.clear()
        try:
            snap = search_now.search("nirvana", Store(":memory:"), depth="deep", timeout=120)
            st = snap["sites"]["vinted-de"]
            self.assertEqual((st["state"], st.get("via")), ("done", "Chrome"), st)
            self.assertGreater(st["found"], 50)
            self.assertIn("vinted-de", json.loads(Path(config.CHROME_SITES_PATH).read_text()))
            self.assertTrue(search_now.use_chrome_first("vinted-de"), "next time it goes straight to Chrome")
            config.BROWSER = "never"
            snap = search_now.search("nirvana", Store(":memory:"), timeout=60)
            self.assertIn("403", snap["sites"]["vinted-de"]["error"], "Chrome turned off: a block is reported")
        finally:
            config.BROWSER = "auto"
            SOURCES["vinted-de"] = keep
            config.SITES, config.VINTED, search_now.session = old
            search_now._sessions.clear()

    def test_5_reopens_with_a_window_when_hidden_chrome_is_refused(self):
        from vintage_finder import browser
        if not os.environ.get("DISPLAY"):
            raise unittest.SkipTest("no screen to open a Chrome window on (run under xvfb-run)")
        keep = config.BROWSER_CHECK_SECONDS
        config.BROWSER_CHECK_SECONDS = 2
        config.BROWSER_SHOW_WINDOW = True  # off by default: a window gets in the way
        os.environ.pop("VF_HEADLESS", None)
        browser.CHROME.close()
        browser.CHROME.ctx = None
        try:
            r = browser.BrowserSession().get(self.base + "/picky?q=1")
            self.assertEqual(r.status_code, 200)
            self.assertTrue(browser.CHROME.visible)
            self.assertGreater(len(vinted.parse(r.text, "de", "EUR")), 50)
        finally:
            config.BROWSER_CHECK_SECONDS = keep
            config.BROWSER_SHOW_WINDOW = False
            browser.CHROME.close()
            browser.CHROME.ctx, browser.CHROME.restarting = None, None
            os.environ["VF_HEADLESS"] = "1"

    def test_7_never_shows_a_window_by_default(self):
        from vintage_finder import browser
        self.assertFalse(config.BROWSER_SHOW_WINDOW)
        self.assertTrue(config.BROWSER_HEADLESS_FIRST)
        os.environ.pop("VF_HEADLESS", None)  # even where a window could open
        browser.CHROME.close()
        browser.CHROME.ctx = None
        keep = config.BROWSER_CHECK_SECONDS
        config.BROWSER_CHECK_SECONDS = 2
        try:
            r = browser.BrowserSession().get(self.base + "/picky?q=2")
            self.assertEqual(r.status_code, 403, "refused: reported, not opened in a window")
            self.assertFalse(browser.CHROME.visible)
            r = browser.BrowserSession().get(self.base + "/catalog?q=fast")
            self.assertEqual(r.status_code, 200)
        finally:
            config.BROWSER_CHECK_SECONDS = keep
            browser.CHROME.close()
            browser.CHROME.ctx = None
            os.environ["VF_HEADLESS"] = "1"

    def test_6_chrome_check_command(self):
        import subprocess
        d = tempfile.mkdtemp()
        try:
            r = subprocess.run([sys.executable, "-m", "vintage_finder", "--chrome-check"], cwd=d, capture_output=True,
                               text=True, timeout=180, env=dict(os.environ, PYTHONPATH=str(ROOT),
                                                                VF_CHECK_URLS=self.base + "/catalog " + self.base + "/picky"))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("/catalog  ->  200", r.stdout)
            self.assertIn("/picky  ->  403", r.stdout, "windowless only here, so the picky site stays blocked")
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_4_ebay_with_keys_never_uses_chrome(self):
        os.environ["EBAY_CLIENT_ID"], os.environ["EBAY_CLIENT_SECRET"] = "a", "b"
        try:
            self.assertFalse(search_now.chrome_allowed("ebay"))
        finally:
            del os.environ["EBAY_CLIENT_ID"], os.environ["EBAY_CLIENT_SECRET"]
        self.assertTrue(search_now.chrome_allowed("ebay"))


# ---------------------------------------------------------------- 7. the program
class Program(unittest.TestCase):
    def test_background_start_search_quit_and_nothing_runs_by_itself(self):
        import subprocess
        d = tempfile.mkdtemp()
        port = free_port()
        env = dict(os.environ, VF_OFFLINE="1", PYTHONPATH=str(ROOT))
        try:
            r = subprocess.run([sys.executable, "-m", "vintage_finder", "--background", "--no-browser", "--port", str(port)],
                               cwd=d, env=env, capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            base = f"http://127.0.0.1:{port}"
            self.assertTrue(wait_for(lambda: Server_up(base)), "background copy isn't answering")
            time.sleep(2)
            db = sqlite3.connect(os.path.join(d, "data/vintage_finder.sqlite"))
            self.assertEqual(db.execute("select count(*) from runs").fetchone()[0], 0, "searched without being asked")
            jid = json.loads(http(base + "/api/search", {"q": "nirvana"})[1])["id"]
            self.assertTrue(wait_for(lambda: json.loads(http(f"{base}/api/job?id={jid}")[1])["done"], 60))
            j = json.loads(http(f"{base}/api/job?id={jid}")[1])
            self.assertTrue(all("offline" in v["error"] for v in j["sites"].values()), j["sites"])
            self.assertEqual(db.execute("select count(*) from runs").fetchone()[0], len(j["sites"]))
            r2 = subprocess.run([sys.executable, "-m", "vintage_finder", "--background", "--no-browser", "--port", str(port)],
                                cwd=d, env=env, capture_output=True, text=True, timeout=60)
            self.assertEqual(r2.returncode, 0)
            self.assertIn("already running", r2.stdout)
            self.assertEqual(http(base + "/api/quit", {})[0], 200)
            self.assertTrue(wait_for(lambda: not Server_up(base), 15), "Quit didn't stop it")
        finally:
            try:
                http(f"http://127.0.0.1:{port}/api/quit", {})
            except Exception:
                pass
            shutil.rmtree(d, ignore_errors=True)

    def test_command_line_search_and_test(self):
        import subprocess
        d = tempfile.mkdtemp()
        env = dict(os.environ, VF_OFFLINE="1", PYTHONPATH=str(ROOT))
        try:
            for args in (["--test"], ["--search", "sade", "--sites", "depop", "vinted-uk"]):
                r = subprocess.run([sys.executable, "-m", "vintage_finder", *args], cwd=d, env=env, capture_output=True,
                                   text=True, timeout=120)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn("offline test mode", r.stdout)
                self.assertIn("different listings", r.stdout)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_replaces_an_old_background_copy(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from vintage_finder import __main__ as app
        quit_called = []

        class Old(BaseHTTPRequestHandler):  # what the always-on version answered
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps({"listings": [], "version": "old", "home": "/x"}).encode())

            def do_POST(self):
                quit_called.append(self.path)
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"{}")
                threading.Thread(target=self.server.shutdown, daemon=True).start()

            def log_message(self, *a):
                pass
        port = free_port()
        old = ThreadingHTTPServer(("127.0.0.1", port), Old)
        threading.Thread(target=old.serve_forever, daemon=True).start()
        info = app.running_copy(port)
        self.assertEqual(info["version"], "old")
        self.assertFalse(app.is_current(info))
        self.assertTrue(app.take_over(port))
        old.server_close()
        self.assertEqual(quit_called, ["/api/quit"])
        self.assertIsNone(app.running_copy(port))


# ---------------------------------------------------------------- 8. the page itself, in a real browser
class Page(unittest.TestCase):
    def test_page_check(self):
        import subprocess
        r = subprocess.run([sys.executable, str(ROOT / "tests/page_check.py")], capture_output=True, text=True, timeout=300)
        if "SKIP" in r.stdout:
            raise unittest.SkipTest(r.stdout.strip())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class Installer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import subprocess
        sys.path.insert(0, str(ROOT / "mac_app"))
        import build_zip
        cls.tmp = Path(tempfile.mkdtemp())
        cls.zip = build_zip.build(cls.tmp / "VintageFinder.zip")
        cls.TOP = build_zip.TOP
        cls.desk = cls.tmp / "home/My Desktop"   # a space in the path on purpose
        cls.desk.mkdir(parents=True)
        subprocess.run(["unzip", "-q", str(cls.zip), "-d", str(cls.desk)], check=True)
        cls.bin = cls.tmp / "bin"   # stand-ins for the Mac-only 'open' and 'osascript'
        cls.bin.mkdir()
        for name in ("open", "osascript"):
            (cls.bin / name).write_text(f'#!/bin/bash\necho "{name} $*" >> "{cls.tmp}/calls.txt"\n')
            (cls.bin / name).chmod(0o755)
        cls.home = cls.tmp / "home"
        cls.env = dict(os.environ, HOME=str(cls.home), VF_APPS=str(cls.home / "Applications"), VF_NO_LAUNCH="1",
                       VF_AGENTS=str(cls.home / "Library/LaunchAgents"),
                       PATH=f"{cls.bin}:{os.environ['PATH']}", VF_OFFLINE="1", VF_NO_TERMINAL="1", VF_SKIP_CHROME="1")
        cls.env.pop("PYTHONPATH", None)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_installer(self):
        import subprocess
        return subprocess.run(["bash", str(self.desk / self.TOP / "Install Vintage Finder.command")], env=self.env,
                              capture_output=True, text=True, timeout=900, stdin=subprocess.DEVNULL)

    def test_1_zip_contents(self):
        import zipfile
        with zipfile.ZipFile(self.zip) as z:
            names = z.namelist()
            modes = {i.filename: (i.external_attr >> 16) & 0o777 for i in z.infolist()}
        top = self.TOP
        self.assertNotEqual(top, "VintageFinder", "the download must not share a name with the installed folder")
        for must in ("Install Vintage Finder.command", "READ ME FIRST.txt", "app/run.command", "app/launch.sh",
                     "app/requirements.txt", "app/vintage_finder/__main__.py", "app/vintage_finder/page.html",
                     "app/vintage_finder/dates.py", "app/vintage_finder/sources/vinted.py", "app/vintage_finder/sources/mercari.py",
                     "app/vintage_finder/search_now.py"):
            self.assertIn(f"{top}/{must}", names)
        self.assertFalse([n for n in names if "__pycache__" in n or n.endswith(".pyc") or "/tests/" in n])
        for x in ("Install Vintage Finder.command", "app/run.command", "app/launch.sh"):
            self.assertEqual(modes[f"{self.TOP}/{x}"] & 0o111, 0o111, x)
        self.assertLess(self.zip.stat().st_size, 2_000_000)

    def test_2_install_update_launch(self):
        import plistlib
        import subprocess
        # an old always-on install: its start-at-login item gets removed
        agents = self.home / "Library/LaunchAgents"
        agents.mkdir(parents=True, exist_ok=True)
        (agents / "local.vintagefinder.plist").write_text("<plist/>")
        r = self.run_installer()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Done!", r.stdout)
        self.assertFalse((agents / "local.vintagefinder.plist").exists(), "the old login item must go")
        self.assertIn("Removed the old start-at-login item", r.stdout)
        dest = self.home / "VintageFinder"
        for f in ("run.command", "launch.sh", "requirements.txt", "icon.png", "ebay_keys.txt", "vintage_finder/__main__.py"):
            self.assertTrue((dest / f).exists(), f)
        self.assertTrue(os.access(dest / "launch.sh", os.X_OK) and os.access(dest / "run.command", os.X_OK))
        app = self.home / "Applications/Vintage Finder.app"
        info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
        exe = app / "Contents/MacOS" / info["CFBundleExecutable"]
        self.assertTrue(os.access(exe, os.X_OK))
        self.assertIn(str(dest / "launch.sh"), exe.read_text())
        self.assertEqual(subprocess.run([str(dest / ".venv/bin/python"), "-c", "import curl_cffi, bs4, requests"]).returncode, 0)

        # your data survives an update
        (dest / "data").mkdir(exist_ok=True)
        (dest / "data/vintage_finder.sqlite").write_bytes(b"kept")
        (dest / "ebay_keys.txt").write_text("APPID\nCERT\n")
        r = self.run_installer()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((dest / "data/vintage_finder.sqlite").read_bytes(), b"kept")
        (dest / "data/vintage_finder.sqlite").unlink()
        self.assertFalse(list(agents.glob("*")), "an update doesn't add a login item either")
        self.assertEqual((dest / "ebay_keys.txt").read_text(), "APPID\nCERT\n")

        # clicking the app: starts in the background, a second click is fine, Quit stops it
        port = free_port()
        # the app's own icon: runs launch.sh on the default port
        if not Server_up(f"http://127.0.0.1:{config.PORT}"):
            r = subprocess.run([str(exe)], env=dict(self.env, BROWSER="true"), capture_output=True, text=True, timeout=120,
                               cwd=str(self.tmp))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(wait_for(lambda: Server_up(f"http://127.0.0.1:{config.PORT}")))
            http(f"http://127.0.0.1:{config.PORT}/api/quit", {})
            self.assertTrue(wait_for(lambda: not Server_up(f"http://127.0.0.1:{config.PORT}"), 15))
        # and with a chosen port, through the launcher's arguments
        r = subprocess.run([str(dest / "launch.sh"), "--no-browser", "--port", str(port)], env=self.env,
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr + (dest / "log.txt").read_text())
        base = f"http://127.0.0.1:{port}"
        self.assertTrue(wait_for(lambda: Server_up(base)), (dest / "log.txt").read_text())
        r = subprocess.run([str(dest / "launch.sh"), "--no-browser", "--port", str(port)], env=self.env,
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0)
        self.assertIn("already running", (dest / "log.txt").read_text())
        http(base + "/api/quit", {})
        self.assertTrue(wait_for(lambda: not Server_up(base), 15))

        # a broken setup is noticed and reported, not a silent failure
        shutil.rmtree(dest / ".venv")
        r = subprocess.run([str(dest / "launch.sh")], env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 1)
        self.assertIn("osascript", (self.tmp / "calls.txt").read_text())
        # ... and run.command rebuilds it
        r = subprocess.run([str(dest / "run.command"), "--help"], env=self.env, capture_output=True, text=True, timeout=900,
                           stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Setting Vintage Finder up again", r.stdout)
        self.assertTrue(os.access(dest / ".venv/bin/python", os.X_OK))

    def test_3_installer_without_app_files(self):
        import subprocess
        lone = self.tmp / "lone"
        lone.mkdir()
        shutil.copy(self.desk / self.TOP / "Install Vintage Finder.command", lone)
        r = subprocess.run(["bash", str(lone / "Install Vintage Finder.command")], env=self.env, capture_output=True,
                           text=True, timeout=60, stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 1)
        self.assertIn("Unzip VintageFinder.zip", r.stdout)


if __name__ == "__main__":
    unittest.main()

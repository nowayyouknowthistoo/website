"""Tests for the Vintage Finder app: every site reader against real saved pages, every way a site can fail,
the database, the local page server, and a full chaos run of the whole app with a fake internet.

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

from vintage_finder import config, net, poller, server  # noqa: E402
from vintage_finder.net import SiteError  # noqa: E402
from vintage_finder.sources import depop, ebay, poshmark, vinted  # noqa: E402
from vintage_finder.store import Store  # noqa: E402

SEED = int(os.environ.get("VF_SEED", "1"))
config.VINTED_ANY_GAP_SECONDS = 0  # the shared Vinted pace has its own test; elsewhere it would only slow tests down


# ---------------------------------------------------------------- saved real pages
def _saved(match, limit=400):
    out = []
    files = glob.glob(str(ROOT / "data/**/*.txt"), recursive=True) + glob.glob(str(ROOT / "data/**/*.json"), recursive=True)
    for f in sorted(files):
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
        for kind in ("vinted", "depop", "poshmark", "ebay"):
            ps = pages(kind)
            if kind == "vinted":
                for r in ps:
                    dom = re.search(r"vinted\.([a-z.]+)/", r["url"]).group(1)
                    if vinted.parse(r["text"], dom):  # some saved searches genuinely found nothing
                        self.by_site.setdefault("vinted." + dom, []).append(r["text"])
            else:
                read = {"depop": depop.parse, "poshmark": poshmark.parse, "ebay": ebay.parse}[kind]
                self.by_site[kind] = [r["text"] for r in ps[:60] if r["text"] and read(r["text"])]

    def page_for(self, url):
        m = re.search(r"vinted\.([a-z.]+)/", url)
        key = "vinted." + m.group(1) if m else next(k for k in ("depop", "poshmark", "ebay") if k in url)
        got = self.by_site.get(key) or self.by_site.get("vinted.com") or [EMPTY_SEARCH]
        return self.rng.choice(got)

    def get(self, url, **kw):
        with self.lock:
            self.calls += 1
            roll, fail = self.rng.random(), self.rng.choice(self.FAILS)
            page = self.page_for(url) if ("/catalog" in url or "/search" in url or "/sch/" in url) else "<html>home</html>"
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
            self.check_items(items, "vinted")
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
        for kind in ("vinted", "depop", "poshmark", "ebay"):
            samples += [(kind, r["text"]) for r in pages(kind)[:6]]
        junk = ["", " ", "<", "<<<>>>", "\x00\xff" * 50, "{\"id\": 123456789, \"title\": \"x", '<img alt="," src="',
                'data-product-card="true"' * 20, '<li class="listItem"><a href="/products/-/">$</a>',
                '<img alt="a, brand: , 1,2,3 $, x" data-testid="product-item-id-1--image--img">',
                "é😀" * 1000, "<html>" + "<div>" * 5000]
        readers = {"vinted": lambda t: vinted.parse(t, "de", "EUR"), "depop": depop.parse,
                   "poshmark": poshmark.parse, "ebay": ebay.parse}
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
                    "poshmark": lambda s: poshmark.search("x", s), "ebay": lambda s: ebay.search("x", s)}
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

    def test_vinted_never_uses_dead_api(self):
        seen = []

        class S:
            def get(self, url, **kw):
                seen.append(url)
                return Resp(200, EMPTY_SEARCH, url)
        for loop in vinted.COUNTRIES:
            vinted.search("nirvana 1994", S(), loop)
        self.assertFalse([u for u in seen if "/api/" in u])
        for loop, (dom, _, cur) in vinted.COUNTRIES.items():
            self.assertTrue(any(f"vinted.{dom}/catalog?" in u and f"currency={cur}" in u for u in seen), loop)

    def test_run_one_never_raises(self):
        st = Store(":memory:")
        for exc in (TimeoutError("t"), ConnectionResetError("r"), OSError("o"), ValueError("v"), KeyError("k"),
                    UnicodeDecodeError("utf-8", b"\xff", 0, 1, "bad"), RuntimeError("x"), SiteError("blocked", True),
                    SiteError("404")):
            def boom(q, s, e=exc):
                raise e
            poller.SOURCES["boom"] = boom
            try:
                got = poller.run_one(st, "boom", None, "q", None, log=lambda *a: None)
            finally:
                del poller.SOURCES["boom"]
            self.assertEqual(got, -1 if isinstance(exc, SiteError) and exc.blocked else 0, exc)
        errs = [r["error"] for r in st.db.execute("select error from runs")]
        self.assertEqual(len(errs), 9)
        self.assertTrue(all(errs))

    def test_blocked_site_backs_off_then_recovers(self):
        calls, sessions = [], []
        state = {"blocked": 3}

        def src(q, s):
            calls.append(time.time())
            if state["blocked"]:
                state["blocked"] -= 1
                raise SiteError("Test said 403 (blocked)", blocked=True)
            return []
        poller.SOURCES["test-site"] = src
        old = (config.BLOCKED_PAUSE_SECONDS, config.BLOCKED_MAX_PAUSE_SECONDS, config.REQUEST_GAP_SECONDS, poller.session)
        config.BLOCKED_PAUSE_SECONDS, config.BLOCKED_MAX_PAUSE_SECONDS, config.REQUEST_GAP_SECONDS = 0.2, 0.5, 0.01
        poller.session = lambda: sessions.append(1) or object()
        stop, logs = threading.Event(), []
        try:
            t = threading.Thread(target=poller.site_loop, args=(Store(":memory:"), "test-site", logs.append, stop))
            t.start()
            time.sleep(2.5)
            stop.set()
            t.join(5)
        finally:
            del poller.SOURCES["test-site"]
            config.BLOCKED_PAUSE_SECONDS, config.BLOCKED_MAX_PAUSE_SECONDS, config.REQUEST_GAP_SECONDS, poller.session = old
        self.assertFalse(t.is_alive(), "site loop didn't stop")
        pauses = [x for x in logs if "pausing" in x]
        self.assertEqual(len(pauses), 3, logs)
        self.assertGreaterEqual(len(sessions), 4, "should reconnect after each block")
        gaps = [b - a for a, b in zip(calls, calls[1:])][:3]
        self.assertTrue(gaps[0] >= 0.19 and gaps[1] >= 0.39 and gaps[2] >= 0.49, gaps)
        self.assertGreater(len(calls), 4, "should carry on once unblocked")


# ---------------------------------------------------------------- 4. database
class Database(unittest.TestCase):
    def item(self, i, **kw):
        return {"site": "vinted", "id": str(i), "url": f"https://www.vinted.de/items/{i}", "title": f"Vintage Nirvana 1993 tee {i}",
                "price": 40.0, "brand": "Giant", "size": "L", "image": "https://images1.vinted.net/x.jpg", **kw}

    def test_damaged_database_is_set_aside(self):
        d = tempfile.mkdtemp()
        try:
            p = Path(d) / "data/vf.sqlite"
            p.parent.mkdir()
            p.write_bytes(b"this is not a database" * 100)
            st = Store(str(p))
            st.save([self.item(1)], query="q", site="vinted-de")
            self.assertEqual(st.counts()["total"], 1)
            self.assertTrue(list(p.parent.glob("vf.sqlite.damaged-*")))
        finally:
            shutil.rmtree(d)

    def test_old_database_upgrades(self):
        d = tempfile.mkdtemp()
        try:
            p = str(Path(d) / "vf.sqlite")
            db = sqlite3.connect(p)
            db.executescript("""create table listings (key text primary key, site text, url text, title text, price real,
              was real, size text, brand text, image text, descr text, band text, query text, score int, modern int,
              flags text, tag text, first_seen real, last_seen real);""")
            db.commit()
            db.close()
            st = Store(p)
            st.save([self.item(1)], query="q", site="x")
            st.save([self.item(2)], query="q", site="x")
            self.assertEqual(st.counts()["new"], 1)
        finally:
            shutil.rmtree(d)

    def test_bad_items_are_skipped_not_fatal(self):
        st = Store(":memory:")
        bad = [{}, {"id": "1"}, {"url": "u"}, self.item(2, title=None), self.item(3, price="12,50"),
               self.item(4, price=float("nan")), self.item(5, title="😀 Nirvana ☮ 1993 ü"), self.item(6, brand=None),
               self.item(7, site=None), self.item(8, title=12345)]
        st.save(bad, query="q", site="vinted-de")
        st.save([self.item(9)], query="q", site="vinted-de")
        rows = st.listings(include_old=True)
        self.assertEqual({r["key"] for r in rows} >= {"vinted:5", "vinted:9"}, True)
        json.dumps(st.listings(include_old=True))

    def test_only_new_posts_count_as_new(self):
        st = Store(":memory:")
        self.assertEqual(st.save([self.item(1), self.item(2)], query="q", site="s"), 0)
        self.assertEqual(st.save([self.item(1), self.item(3)], query="q", site="s"), 1)
        self.assertEqual(st.save([], query="q2", site="s"), 0)
        self.assertEqual(st.save([self.item(4)], query="q2", site="s"), 0, "first real look at q2 is baseline")
        self.assertEqual([r["key"] for r in st.listings()], ["vinted:3"])

    def test_many_threads_at_once(self):
        d = tempfile.mkdtemp()
        try:
            st = Store(str(Path(d) / "vf.sqlite"))
            errs = []

            def writer(k):
                try:
                    for j in range(40):
                        st.save([self.item(k * 1000 + j)], query=f"q{k}", site=f"s{k}")
                        st.log_run(f"s{k}", "q", 1, 1)
                        st.listings()
                        st.status()
                        st.counts()
                except Exception as e:
                    errs.append(e)
            ts = [threading.Thread(target=writer, args=(k,)) for k in range(14)]
            [t.start() for t in ts]
            [t.join() for t in ts]
            self.assertEqual(errs, [])
            self.assertEqual(st.counts()["total"], 14 * 40)
        finally:
            shutil.rmtree(d)


# ---------------------------------------------------------------- 5. local page server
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


class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp()
        cls.old_watches = config.WATCHES_PATH
        config.WATCHES_PATH = str(Path(cls.dir) / "watches.json")
        cls.store = Store(str(Path(cls.dir) / "vf.sqlite"))
        cls.port = free_port()
        cls.srv = server.make_server(cls.store, cls.port)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        config.WATCHES_PATH = cls.old_watches
        shutil.rmtree(cls.dir)

    def test_page_and_api(self):
        code, body = http(self.base + "/")
        self.assertEqual(code, 200)
        self.assertIn(b"<html", body.lower())
        for q in ("", "?after=0", "?after=abc", "?after=", "?old=1", "?after=1e400", "?after=-5&old=x"):
            code, body = http(self.base + "/api/listings" + q)
            self.assertEqual(code, 200, q)
            self.assertIn("listings", json.loads(body))
        self.assertEqual(http(self.base + "/nope")[0], 404)
        self.assertEqual(http(self.base + "/../../etc/passwd")[0], 404)

    def test_watch_box(self):
        self.assertEqual(json.loads(http(self.base + "/api/watch", {"add": "Mudhoney"})[1])["watches"][0], "Mudhoney")
        self.assertEqual(json.loads(http(self.base + "/api/watch", {"add": "mudhoney"})[1])["watches"].count("Mudhoney"), 1)
        self.assertNotIn("Mudhoney", json.loads(http(self.base + "/api/watch", {"remove": "MUDHONEY"})[1])["watches"])
        for raw in (b"not json", b"[1,2]", b'"str"', b"", b"null", b"{\"add\": 5}"):
            self.assertIn(http(self.base + "/api/watch", raw=raw)[0], (200, 400), raw)
        self.assertEqual(http(self.base + "/api/other", {"add": "x"})[0], 404)
        self.assertEqual(len(http(self.base + "/api/watch", {"add": "x" * 5000})[1]) < 5000, True)

    def test_watch_file_damaged(self):
        Path(config.WATCHES_PATH).write_text("{{{not json")
        self.assertEqual(poller.load_watches(), [])
        Path(config.WATCHES_PATH).write_text('{"a": 1}')
        self.assertEqual(poller.load_watches(), [])
        for bad in ("5", "null", '"text"', "", "\x00\xff"):
            Path(config.WATCHES_PATH).write_text(bad)
            self.assertEqual(poller.load_watches(), [], bad)
        Path(config.WATCHES_PATH).write_text('["ok", 5, null, "  "]')
        self.assertEqual(poller.load_watches(), ["ok"])

    def test_second_copy_and_busy_port(self):
        from vintage_finder import __main__ as app
        self.assertTrue(app.already_running(self.port))
        out = []
        old_print, old_open = app.print if hasattr(app, "print") else print, app.webbrowser.open
        app.webbrowser.open = lambda u: out.append(u)
        try:
            app.main(["--port", str(self.port)])  # already running: opens the page and returns
        finally:
            app.webbrowser.open = old_open
        self.assertEqual(out, [f"http://localhost:{self.port}/"])
        # someone else's program on the port: the app moves to the next free port
        busy = socket.socket()
        busy.bind(("127.0.0.1", 0))
        busy.listen(1)
        p = busy.getsockname()[1]
        self.assertFalse(app.already_running(p))
        srv = None
        for port in range(p, p + 10):
            try:
                srv = server.make_server(self.store, port)
                break
            except OSError:
                continue
        busy.close()
        self.assertIsNotNone(srv)
        self.assertNotEqual(srv.server_address[1], p)
        srv.server_close()


# ---------------------------------------------------------------- 6. the whole app, with a flaky fake internet
class ChaosRun(unittest.TestCase):
    def test_full_app_under_failures(self):
        for kind in ("vinted", "depop", "poshmark", "ebay"):
            need(kind)
        d = tempfile.mkdtemp()
        saved = {k: getattr(config, k) for k in ("WATCHES_PATH", "REQUEST_GAP_SECONDS", "VINTED_GAP_SECONDS",
                                                 "BLOCKED_PAUSE_SECONDS", "BLOCKED_MAX_PAUSE_SECONDS")}
        old_session = poller.session
        netw = FakeNet(SEED)
        stop = threading.Event()
        try:
            config.WATCHES_PATH = str(Path(d) / "watches.json")
            config.REQUEST_GAP_SECONDS = config.VINTED_GAP_SECONDS = 0.01
            config.BLOCKED_PAUSE_SECONDS, config.BLOCKED_MAX_PAUSE_SECONDS = 0.05, 0.2
            poller.session = lambda: FakeSession(netw)
            st = Store(str(Path(d) / "vf.sqlite"))
            port = free_port()
            srv = server.make_server(st, port)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            logs = []
            before = threading.active_count()
            threading.Thread(target=poller.forever, args=(st, logs.append, stop), daemon=True).start()
            time.sleep(1)
            http(f"http://127.0.0.1:{port}/api/watch", {"add": "kurt cobain"})
            deadline, codes = time.time() + 12, []
            while time.time() < deadline:
                code, body = http(f"http://127.0.0.1:{port}/api/listings?old=1")
                codes.append(code)
                time.sleep(0.5)
            alive = threading.active_count() - before
            stop.set()
            srv.shutdown()
            self.assertTrue(all(c == 200 for c in codes), codes)
            self.assertGreaterEqual(alive, len(poller.loops()), "a site loop died")
            rows = st.listings(include_old=True, limit=100000)
            got_sites = {r["site"] for r in rows}
            self.assertEqual(got_sites, {"vinted", "depop", "poshmark", "ebay"}, got_sites)
            vinted_hosts = {re.search(r"vinted\.([a-z.]+)/", r["url"]).group(1) for r in rows if r["site"] == "vinted"}
            self.assertGreaterEqual(len(vinted_hosts), 8, vinted_hosts)
            status = {s["site"]: s for s in st.status()}
            self.assertEqual(set(status), set(poller.loops()))
            self.assertTrue(any("pausing" in x for x in logs), "no block was ever simulated?")
            self.assertGreater(netw.calls, 200)
            json.loads(http(f"http://127.0.0.1:{port}/api/listings")[1] if False else json.dumps(rows[:5]))
            print(f"\n    chaos run seed {SEED}: {netw.calls} fake requests, {len(rows)} listings stored, "
                  f"{sum(1 for x in logs if 'pausing' in x)} block pauses, {len(vinted_hosts)} Vinted countries")
        finally:
            stop.set()
            poller.session = old_session
            for k, v in saved.items():
                setattr(config, k, v)
            shutil.rmtree(d, ignore_errors=True)


# ---------------------------------------------------------------- 7. the search box: every site at once
class SearchNow(unittest.TestCase):
    def setUp(self):
        from vintage_finder import search_now
        self.sn = search_now
        self.saved = dict(poller.SOURCES)
        self.old_pause = config.BLOCKED_PAUSE_SECONDS
        self.old_gap = config.SEARCH_PAGE_GAP_SECONDS
        config.SEARCH_PAGE_GAP_SECONDS = 0
        search_now._sessions.clear()
        search_now._blocked_until.clear()
        search_now.session = lambda: object()

    def tearDown(self):
        poller.SOURCES.clear()
        poller.SOURCES.update(self.saved)
        config.BLOCKED_PAUSE_SECONDS = self.old_pause
        config.SEARCH_PAGE_GAP_SECONDS = self.old_gap
        self.sn.session = net.session

    def fake(self, site, n):
        return [{"site": site.split("-")[0], "id": f"{site}{i}", "url": f"https://x/{site}/{i}",
                 "title": f"Vintage Nirvana 1993 tee {i}", "price": 10.0 + i, "image": "https://x/i.jpg"} for i in range(n)]

    def test_mixed_results(self):
        poller.SOURCES.clear()
        poller.SOURCES["depop"] = lambda q, s, page=1: self.fake("depop", 3)
        poller.SOURCES["ebay"] = lambda q, s, page=1: (_ for _ in ()).throw(SiteError("eBay said 403 (blocked)", True))
        poller.SOURCES["poshmark"] = lambda q, s, page=1: (_ for _ in ()).throw(TimeoutError("slow"))
        poller.SOURCES["vinted-uk"] = lambda q, s, page=1: self.fake("vinted-uk", 5) + self.fake("vinted-uk", 2)  # dupes
        st = Store(":memory:")
        out = self.sn.search("  kurt   cobain ", st, sites=["depop", "ebay", "poshmark", "vinted-uk"])
        self.assertEqual(out["query"], "kurt cobain")
        self.assertEqual(len(out["listings"]), 8)
        self.assertEqual(out["sites"]["depop"], {"found": 3, "error": ""})
        self.assertIn("403", out["sites"]["ebay"]["error"])
        self.assertIn("TimeoutError", out["sites"]["poshmark"]["error"])
        self.assertTrue(all(r["flags"] is not None and r["band"] == "Nirvana" for r in out["listings"]))
        json.dumps(out)
        self.assertEqual(st.counts()["total"], 8)
        self.assertEqual(st.counts()["new"], 0, "search results aren't 'newly posted'")
        self.sn.search("kurt cobain", st, sites=["depop", "vinted-uk"])
        poller.SOURCES["depop"] = lambda q, s, page=1: self.fake("depop", 6)
        self.sn.search("kurt cobain", st, sites=["depop"])
        self.assertEqual(st.counts()["new"], 0, "searching again must not fill the new-posts inbox")
        self.assertEqual(st.listings(), [])
        again = self.sn.search("kurt cobain", st, sites=["ebay"])
        self.assertIn("paused", again["sites"]["ebay"]["error"], "a blocked site rests instead of being hit again")

    def test_reads_several_pages(self):
        asked = []

        def pages(q, s, page=1):
            asked.append(page)
            if page == 4:
                raise SiteError("eBay said 500", False)
            return [{"site": "ebay", "id": f"p{page}-{i}", "url": f"https://x/{page}/{i}", "title": "Nirvana tee",
                     "price": 20.0} for i in range(50)]
        poller.SOURCES.clear()
        poller.SOURCES["ebay"] = pages
        poller.SOURCES["depop"] = lambda q, s, page=1: self.fake("depop", 40)  # repeats itself: stop at page 2
        out = self.sn.search("nirvana", Store(":memory:"), sites=["ebay", "depop"])
        self.assertEqual(asked, [1, 2, 3, 4])
        self.assertEqual(out["sites"]["ebay"]["found"], 150, "a later-page error keeps what was found")
        self.assertIn("stopped at page 4", out["sites"]["ebay"]["error"])
        self.assertEqual(out["sites"]["depop"]["found"], 40)
        self.assertEqual(len(out["listings"]), 190)

    def test_page_limit_per_site(self):
        asked = []
        poller.SOURCES.clear()
        poller.SOURCES["vinted-de"] = lambda q, s, page=1: asked.append(page) or [
            {"site": "vinted", "id": f"{page}-{i}", "url": f"https://x/{page}/{i}", "title": "t"} for i in range(96)]
        out = self.sn.search("x", None, sites=["vinted-de"])
        self.assertEqual(asked, list(range(1, config.SEARCH_PAGES["vinted"] + 1)))
        self.assertEqual(out["sites"]["vinted-de"]["found"], 96 * config.SEARCH_PAGES["vinted"])

    def test_slow_site_is_skipped_not_waited_for(self):
        poller.SOURCES.clear()
        poller.SOURCES["depop"] = lambda q, s, page=1: self.fake("depop", 2)
        poller.SOURCES["ebay"] = lambda q, s, page=1: time.sleep(3) or self.fake("ebay", 1)
        t = time.time()
        out = self.sn.search("x", None, sites=["depop", "ebay"], timeout=1)
        self.assertLess(time.time() - t, 2.5)
        self.assertIn("too slow", out["sites"]["ebay"]["error"])
        self.assertEqual(out["sites"]["depop"]["found"], 2)

    def test_real_pages_through_search(self):
        for kind in ("vinted", "depop", "poshmark", "ebay"):
            need(kind)
        netw = FakeNet(SEED, fail_rate=0)
        self.sn.session = lambda: FakeSession(netw)
        out = self.sn.search("nirvana", Store(":memory:"))
        self.assertEqual(set(out["sites"]), set(poller.loops()))
        self.assertTrue(all(v["found"] > 0 and not v["error"] for v in out["sites"].values()), out["sites"])
        self.assertEqual({r["site"] for r in out["listings"]}, {"vinted", "depop", "poshmark", "ebay"})


# ---------------------------------------------------------------- 8. the app as a whole program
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


class Program(unittest.TestCase):
    def test_background_start_search_quit(self):
        import subprocess
        d = tempfile.mkdtemp()
        port = free_port()
        env = dict(os.environ, VF_OFFLINE="1", PYTHONPATH=str(ROOT))
        try:
            r = subprocess.run([sys.executable, "-m", "vintage_finder", "--background", "--no-browser", "--port", str(port)],
                               cwd=d, env=env, capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            base = f"http://127.0.0.1:{port}"
            self.assertTrue(wait_for(lambda: http(base + "/api/listings")[0] == 200), "background copy isn't answering")
            code, body = http(base + "/api/search", {"q": "nirvana"}, timeout=90)  # Vinted countries take turns
            self.assertEqual(code, 200)
            j = json.loads(body)
            self.assertEqual(j["listings"], [])
            self.assertTrue(all("offline" in v["error"] for v in j["sites"].values()), j["sites"])
            self.assertEqual(http(base + "/api/search", {"q": "  "})[0], 400)
            # a second start while it runs just reports it and exits cleanly
            r2 = subprocess.run([sys.executable, "-m", "vintage_finder", "--background", "--no-browser", "--port", str(port)],
                                cwd=d, env=env, capture_output=True, text=True, timeout=60)
            self.assertEqual(r2.returncode, 0)
            self.assertIn("already running", r2.stdout)
            self.assertEqual(http(base + "/api/quit", {})[0], 200)
            self.assertTrue(wait_for(lambda: not Server_up(base), 15), "Quit didn't stop it")
            self.assertTrue((Path(d) / "data/vintage_finder.sqlite").exists())
        finally:
            try:
                http(f"http://127.0.0.1:{port}/api/quit", {})
            except Exception:
                pass
            shutil.rmtree(d, ignore_errors=True)


class AlwaysOn(unittest.TestCase):
    """The parts that make it an always-on app: replacing an old copy, notifications, the shared Vinted pace."""

    def test_new_version_replaces_old_copy_and_keeps_its_listings(self):
        import subprocess
        old_dir, new_dir = tempfile.mkdtemp(), tempfile.mkdtemp()
        port = free_port()
        old_store = Store(os.path.join(old_dir, "old.sqlite"))
        items = [{"site": "depop", "id": f"x{i}", "url": f"https://www.depop.com/products/x{i}/",
                  "title": f"Vintage 1993 Nirvana tee {i}", "price": 40.0 + i, "image": "https://x/i.jpg"} for i in range(25)]
        old_store.save(items, query="nirvana", site="depop", old=True)
        saved_version = server.VERSION
        server.VERSION = "an-old-version"  # (put back below, once the old copy has been replaced)
        srv = server.make_server(old_store, port)

        def serve():
            srv.serve_forever()
            srv.server_close()
        t = threading.Thread(target=serve, daemon=True)
        t.start()
        env = dict(os.environ, VF_OFFLINE="1", PYTHONPATH=str(ROOT))
        try:
            r = subprocess.run([sys.executable, "-m", "vintage_finder", "--background", "--no-browser", "--port", str(port)],
                               cwd=new_dir, env=env, capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("older copy", r.stdout)
            t.join(15)
            server.VERSION = saved_version
            self.assertFalse(t.is_alive(), "the old copy wasn't stopped")
            new = Store(os.path.join(new_dir, config.DB_PATH))
            self.assertEqual(new.counts()["total"], 25, "listings found by the old copy were lost")
            row = new.db.execute("select * from listings where key='depop:x3'").fetchone()
            self.assertEqual(row["price"], 43.0)
            self.assertEqual(row["baseline"], 1)
            info = __import__("vintage_finder.__main__", fromlist=["x"]).running_copy(port)
            if info is None:  # took the next port because the old socket was slow to close
                info = __import__("vintage_finder.__main__", fromlist=["x"]).running_copy(port + 1)
                port += 1
            self.assertEqual(info["version"], saved_version)
        finally:
            server.VERSION = saved_version
            for p in (port, port + 1):
                try:
                    http(f"http://127.0.0.1:{p}/api/quit", {})
                except Exception:
                    pass
            shutil.rmtree(old_dir, ignore_errors=True)
            shutil.rmtree(new_dir, ignore_errors=True)

    def test_current_copy_detection(self):
        main = __import__("vintage_finder.__main__", fromlist=["x"])
        from vintage_finder import VERSION
        code = str(ROOT / "vintage_finder")
        self.assertTrue(main.is_current({"version": VERSION, "home": str(ROOT), "code": code}))
        self.assertFalse(main.is_current({"version": "old", "home": str(ROOT), "code": code}))
        self.assertFalse(main.is_current({"version": None, "home": None, "code": None}), "pre-versioning copies")
        gone = tempfile.mkdtemp()
        shutil.rmtree(gone)
        self.assertFalse(main.is_current({"version": VERSION, "home": gone, "code": gone + "/vintage_finder"}),
                         "a copy whose folder was deleted must be replaced")

    def test_notifications(self):
        from vintage_finder import notify
        self.assertIsNone(notify.summary([]))
        self.assertIsNone(notify.summary([{"title": "Nirvana reprint", "modern": 1, "site": "ebay"}]))
        title, text = notify.summary([
            {"title": "Vintage 1992 Nirvana Nevermind tee", "price": 80.0, "site": "depop", "score": 5, "modern": 0},
            {"title": 'Sade "Love Deluxe" 1992 \\ tour', "price": None, "site": "vinted", "score": 3, "modern": 0},
            {"title": "2023 reprint", "price": 20, "site": "ebay", "score": 0, "modern": 1}])
        self.assertEqual(title, "2 new shirts posted")
        self.assertIn("Nirvana Nevermind", text)
        self.assertIn("$80", text)
        self.assertTrue(text.index("Nirvana") < text.index("Sade"), "most vintage first")
        sent = []
        st = Store(":memory:")
        stop = threading.Event()
        old = config.NOTIFY_EVERY_SECONDS
        config.NOTIFY_EVERY_SECONDS = 0.3
        try:
            t = threading.Thread(target=notify.watch, args=(st, stop, lambda *a: sent.append(a)), daemon=True)
            t.start()
            st.save(items := [{"site": "depop", "id": "a", "url": "https://x/a", "title": "Vintage Nirvana 1993 tee"}],
                    query="q", site="depop")  # first look: already up, no notification
            time.sleep(0.8)
            self.assertEqual(sent, [])
            st.save([{"site": "depop", "id": "b", "url": "https://x/b", "title": "Vintage Nirvana 1993 tee",
                      "price": 30.0}], query="q", site="depop")
            self.assertTrue(wait_for(lambda: sent, 5), "no notification for a newly posted shirt")
            self.assertEqual(sent[0][0], "1 new shirt posted")
            n = len(sent)
            time.sleep(0.8)
            self.assertEqual(len(sent), n, "told twice about the same shirt")
        finally:
            stop.set()
            config.NOTIFY_EVERY_SECONDS = old
        self.assertFalse(notify.send("t", "x") and sys.platform != "darwin")

    def test_vinted_countries_share_one_pace(self):
        old = config.VINTED_ANY_GAP_SECONDS
        config.VINTED_ANY_GAP_SECONDS = 0.25
        vinted._pace["next"] = 0.0
        times = []
        try:
            def go():
                vinted._wait_turn()
                times.append(time.time())
            ts = [threading.Thread(target=go) for _ in range(6)]
            [t.start() for t in ts]
            [t.join() for t in ts]
        finally:
            config.VINTED_ANY_GAP_SECONDS = old
        times.sort()
        gaps = [b - a for a, b in zip(times, times[1:])]
        self.assertTrue(all(g >= 0.2 for g in gaps), gaps)

    def test_status_covers_the_last_hour(self):
        st = Store(":memory:")
        st.log_run("depop", "q", 0, 0, "Depop said 403 (blocked)")
        st.db.execute("update runs set at = at - 1800")
        st.log_run("ebay", "q", 0, 0, "old")
        st.db.execute("update runs set at = at - 7200 where site = 'ebay'")
        got = {r["site"]: r for r in st.status()}
        self.assertIn("depop", got, "a site paused for 30 minutes must still show why")
        self.assertIn("403", got["depop"]["last_error"])
        self.assertNotIn("ebay", got)

    def test_everything_view_api(self):
        st = Store(":memory:")
        st.save([{"site": "depop", "id": f"o{i}", "url": f"https://x/o{i}", "title": "Vintage Nirvana 1993 tee"}
                 for i in range(5)], query="q", site="depop")   # already up
        st.save([{"site": "depop", "id": "n1", "url": "https://x/n1", "title": "Vintage Nirvana 1993 tee"}],
                query="q", site="depop")                        # newly posted
        port = free_port()
        srv = server.make_server(st, port)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            base = f"http://127.0.0.1:{port}"
            new = json.loads(http(base + "/api/listings")[1])
            every = json.loads(http(base + "/api/listings?old=1")[1])
            self.assertEqual([r["key"] for r in new["listings"]], ["depop:n1"])
            self.assertEqual(len(every["listings"]), 6)
            self.assertEqual(sum(r["baseline"] == 0 for r in every["listings"]), 1)
            self.assertTrue(every["version"] and every["home"] and every["code"])
        finally:
            srv.shutdown()
            srv.server_close()


def Server_up(base):
    try:
        return http(base + "/api/listings?after=9e12")[0] == 200
    except Exception:
        return False


# ---------------------------------------------------------------- 9. installer + launcher on a pretend Mac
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
                       PATH=f"{cls.bin}:{os.environ['PATH']}", VF_OFFLINE="1", VF_NO_TERMINAL="1")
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
                     "app/vintage_finder/notify.py", "app/vintage_finder/sources/vinted.py",
                     "app/vintage_finder/search_now.py"):
            self.assertIn(f"{top}/{must}", names)
        self.assertFalse([n for n in names if "__pycache__" in n or n.endswith(".pyc") or "/tests/" in n])
        for x in ("Install Vintage Finder.command", "app/run.command", "app/launch.sh"):
            self.assertEqual(modes[f"{self.TOP}/{x}"] & 0o111, 0o111, x)
        self.assertLess(self.zip.stat().st_size, 2_000_000)

    def test_2_install_update_launch(self):
        import plistlib
        import subprocess
        r = self.run_installer()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Done!", r.stdout)
        dest = self.home / "VintageFinder"
        for f in ("run.command", "launch.sh", "requirements.txt", "icon.png", "ebay_keys.txt", "vintage_finder/__main__.py"):
            self.assertTrue((dest / f).exists(), f)
        self.assertTrue(os.access(dest / "launch.sh", os.X_OK) and os.access(dest / "run.command", os.X_OK))
        app = self.home / "Applications/Vintage Finder.app"
        info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
        exe = app / "Contents/MacOS" / info["CFBundleExecutable"]
        self.assertTrue(os.access(exe, os.X_OK))
        self.assertIn(str(dest / "launch.sh"), exe.read_text())
        agent = plistlib.loads((self.home / "Library/LaunchAgents/local.vintagefinder.plist").read_bytes())
        self.assertEqual(agent["ProgramArguments"], ["/bin/bash", str(dest / "launch.sh"), "--no-browser"])
        self.assertTrue(agent["RunAtLoad"] and agent["AbandonProcessGroup"])
        self.assertEqual(subprocess.run([str(dest / ".venv/bin/python"), "-c", "import curl_cffi, bs4, requests"]).returncode, 0)

        # your data survives an update
        (dest / "data").mkdir(exist_ok=True)
        (dest / "data/watches.json").write_text('["mudhoney"]')
        (dest / "ebay_keys.txt").write_text("APPID\nCERT\n")
        r = self.run_installer()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((dest / "data/watches.json").read_text(), '["mudhoney"]')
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

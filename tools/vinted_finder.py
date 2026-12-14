#!/usr/bin/env python3
"""Vinted finder: search every Vinted country site at once, for free, from your own computer.

How to use
  * Double-click this file (Python Launcher runs it), or in a terminal:  python3 vinted_finder.py "nirvana in utero"
  * Type what to search for, press Enter, and wait about a minute.
  * Your browser opens a results page with photos, sorted priciest first. The page and a .json copy are saved in
    the "vinted_results" folder next to this file (send the .json to Claude to build a full report).

Vinted's bot check refuses plain Python, so the first run offers to install one free add-on (curl_cffi), which
lets it connect the way Chrome does. It asks Vinted the same questions its own website asks, slowly (about one
request a second), from your own internet connection.
"""
import html
import http.cookiejar
import json
import re
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from datetime import datetime
from pathlib import Path

try:
    from curl_cffi import requests as chrome   # connects the way Chrome does, so Vinted's bot check lets it in
except ImportError:
    chrome = None

SITES = [  # (domain ending, short name, countries it covers)
    ("de", "EU West", "Germany, France, Spain, Italy, Netherlands, Belgium, Austria, Luxembourg"),
    ("cz", "EU Central", "Czechia, Poland, Hungary, Romania, Croatia, Slovakia, Slovenia"),
    ("dk", "Nordic & Baltic", "Denmark, Sweden, Finland, Estonia, Latvia, Lithuania"),
    ("ie", "Ireland", "Ireland"), ("pt", "Portugal", "Portugal"), ("gr", "Greece", "Greece"),
    ("co.uk", "UK", "United Kingdom"), ("com", "USA", "United States"), ("com.au", "Australia", "Australia"),
]
# Units of each currency per 1 US dollar (approximate, December 2026)
PER_USD = {"USD": 1, "EUR": 0.92584, "GBP": 0.75, "CZK": 22.589, "DKK": 6.9189, "AUD": 1.5225, "PLN": 3.95,
           "SEK": 10.6, "HUF": 365, "RON": 4.61, "CAD": 1.39}
ORDERS = {"1": ("price_high_to_low", "priciest first"), "2": ("newest_first", "newest first"),
          "3": ("price_low_to_high", "cheapest first"), "4": ("relevance", "most relevant")}
CLOTHES = "5,1904"          # men's + women's clothing, the filter the earlier hunts used
PER_PAGE = 96
PAUSE = 1.2                 # seconds between requests, so Vinted isn't hammered
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0.0.0 Safari/537.36")
CUES = [(r"poster ?print|jeff ross", "poster print"), (r"sounds mag", "Sounds Magazine"),
        (r"prototype|sample", "prototype / sample"), (r"promo", "promo"), (r"backstage pass|\bsogo\b", "Backstage Pass"),
        (r"\bacme\b", "Acme"), (r"muddy banks", "Muddy Banks"), (r"sea ?horse", "seahorse"), (r"pagan cross", "Pagan Cross"),
        (r"\bcrew\b(?! ?neck| ?sweat)|\bstaff\b|all access", "crew / staff"), (r"bootleg", "bootleg"),
        (r"single ?stitch", "single stitch"), (r"\b(tour|concert)\b", "tour"),
        (r"\b19[89]\d\b|\b(80|90)'?s\b", "says 80s/90s"), (r"tag ?(cut|removed|missing)|no tag", "tag removed"),
        (r"helter ?skelter", "Helter Skelter"), (r"black ?sheep", "Black Sheep"), (r"empyre", "Empyre")]
TAGS = re.compile(r"\b(brockum|giant|tultex|screen ?stars|oneita|winterland|stedman|hanes beefy|fruit of the loom|"
                  r"anvil|signal|jerzees|murina|rockware)\b", re.I)


CURRENCY = {"de": "EUR", "cz": "CZK", "dk": "DKK", "ie": "EUR", "pt": "EUR", "gr": "EUR", "co.uk": "GBP", "com": "USD",
            "com.au": "AUD"}
# One result card on Vinted's normal search page: <img alt="TITLE, brand: B, condition: C, size: S, 9.00 $, 10.15 $" ...>
CARD = re.compile(r'<img alt="([^"]+)"[^>]*?data-testid="product-item-id-(\d+)--image--img"[^>]*?src="([^"]+)"')
CARD_HREF = re.compile(r'data-testid="product-item-id-(\d+)--overlay-link"[^>]*?href="([^"]+)"')


VERSION = "5 (Dec 14, double-checks empty results)"
SAVED_ERRORS = set()


class Blocked(Exception):
    pass


def load_chrome():
    """Offer to install curl_cffi once if it's missing. Returns True when it's ready to use."""
    global chrome
    if chrome:
        return True
    print("Vinted blocks plain Python, so this needs one free add-on (curl_cffi). It installs once, in about 10 s.")
    if ask("Install it now? (y/n) [y]: ", "y").lower() == "n":
        return False
    for extra in ([], ["--user"]):
        r = subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
                            *extra, "curl_cffi"])
        if r.returncode == 0:
            break
    try:
        import importlib, site
        importlib.invalidate_caches()
        if site.ENABLE_USER_SITE and site.getusersitepackages() not in sys.path:
            sys.path.append(site.getusersitepackages())
        from curl_cffi import requests as chrome
        print("Add-on installed.\n")
        return True
    except ImportError:
        print("\nThe add-on didn't install. In Terminal run:  python3 -m pip install curl_cffi   then try again.\n")
        return False


def opener():
    if chrome:
        return chrome.Session(impersonate="chrome")
    jar = http.cookiejar.CookieJar()
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def get(op, url, accept):
    if chrome:
        r = op.get(url, headers={"Accept": accept, "Accept-Language": "en-GB,en;q=0.9"}, timeout=30)
        if r.status_code >= 400:
            host = urllib.parse.urlsplit(url).hostname or "vinted"
            where = urllib.parse.urlsplit(str(getattr(r, "url", "") or url))
            key = (r.status_code, host)
            if key not in SAVED_ERRORS:      # keep one copy of what Vinted sent back, to work out what went wrong
                SAVED_ERRORS.add(key)
                dump = Path(__file__).resolve().parent / "vinted_results" / f"error_{r.status_code}_{host}.html"
                dump.parent.mkdir(exist_ok=True)
                dump.write_text(f"<!-- asked for: {url}\n     ended at: {where.geturl()} -->\n" + (r.text or ""),
                                encoding="utf-8")
            raise urllib.error.HTTPError(url, r.status_code, f"{r.reason or ''} at {where.path or '/'}", None, None)
        return r.text
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept, "Accept-Language": "en-GB,en;q=0.9"})
    with op.open(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def money(item):
    p = item.get("price")
    if isinstance(p, dict):
        amount, cur = p.get("amount"), p.get("currency_code")
    else:
        amount, cur = p, item.get("currency")
    try:
        amount = float(amount)
    except (TypeError, ValueError):
        return None, cur or "", None
    usd = round(amount / PER_USD[cur]) if cur in PER_USD else None
    return amount, cur or "", usd


def photo(item):
    ph = item.get("photo") or {}
    for t in ph.get("thumbnails") or []:
        if t.get("type") in ("thumb310x430", "thumb364x428") and t.get("url"):
            return t["url"]
    return ph.get("url") or ""


def read_cards(text, base, domain):
    """Listings from Vinted's normal search page (used when its hidden results address doesn't answer)."""
    hrefs = dict(CARD_HREF.findall(text))
    out = []
    for alt, iid, src in CARD.findall(text):
        alt = html.unescape(alt)
        m = re.search(r",\s*([\d.]+)\s*[^\d,]+,\s*[\d.]+\s*[^\d,]+$", alt) or re.search(r",\s*([\d.]+)\s*[^\d,]+$", alt)
        head = alt[:m.start()] if m else alt
        fields = dict((k.lower(), v.strip()) for k, v in re.findall(r", (brand|condition|size): ([^,]+)", head))
        cut = re.search(r", (?:brand|condition|size): ", head)
        amount = float(m.group(1)) if m else None
        cur = CURRENCY.get(domain, "")
        path = hrefs.get(iid, f"/items/{iid}").split("?")[0]
        out.append({"id": iid, "title": (head[:cut.start()] if cut else head).strip(), "brand": fields.get("brand", ""),
                    "size": fields.get("size", ""), "condition": fields.get("condition", ""), "price": amount,
                    "currency": cur, "usd": round(amount / PER_USD[cur]) if amount and cur in PER_USD else None,
                    "photo": html.unescape(src), "url": path if path.startswith("http") else base + path,
                    "site": domain})
    return out


def search_page(op, base, domain, query, order, page, clothes):
    """Reads Vinted's normal search page, the same one you'd see in a browser."""
    params = [("search_text", query)] + ([("catalog[]", "5"), ("catalog[]", "1904")] if clothes else []) + \
        [("currency", CURRENCY.get(domain, "EUR")), ("order", order), ("page", page)]
    try:
        text = get(op, f"{base}/catalog?" + urllib.parse.urlencode(params), "text/html")
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            raise Blocked(f"Vinted said {e.code} ({'blocked' if e.code == 403 else 'too many requests'})")
        raise
    got = read_cards(text, base, domain)
    if not got and page == 1 and "product-item-id" not in text:
        dump = Path(__file__).resolve().parent / "vinted_results" / f"debug_{domain}.html"
        dump.parent.mkdir(exist_ok=True)
        dump.write_text(text, encoding="utf-8")
        raise Blocked(f"no listings on the normal search page either (saved as {dump.name}; if you expected some, "
                      "send it to Claude)")
    return got


def search_site(domain, query, order, pages, clothes, log):
    base = f"https://www.vinted.{domain}"
    op = opener()
    try:
        get(op, base + "/", "text/html")      # picks up the visitor cookie Vinted's own pages use
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            raise Blocked(f"Vinted said {e.code} ({'blocked' if e.code == 403 else 'too many requests'})")
        if e.code == 404:
            raise Blocked("this Vinted site isn't open right now (404)")
        raise
    time.sleep(PAUSE)
    found, use_page = [], False
    for page in range(1, pages + 1):
        if use_page:
            items = search_page(op, base, domain, query, order, page, clothes)
            found += items
            log(f"page {page}: {len(items)}")
            if len(items) < 20:
                break
            time.sleep(PAUSE)
            continue
        params = {"search_text": query, "order": order, "page": page, "per_page": PER_PAGE}
        if clothes:
            params["catalog_ids"] = CLOTHES
        url = f"{base}/api/v2/catalog/items?" + urllib.parse.urlencode(params)
        for attempt in (1, 2):
            try:
                data = json.loads(get(op, url, "application/json, text/plain, */*"))
                break
            except urllib.error.HTTPError as e:
                if e.code == 401 and attempt == 1:     # visitor cookie expired: get a new one and retry once
                    get(op, base + "/", "text/html")
                    time.sleep(PAUSE)
                    continue
                if e.code in (403, 429):
                    raise Blocked(f"Vinted said {e.code} ({'blocked' if e.code == 403 else 'too many requests'})")
                if e.code in (404, 410):          # hidden address moved: read the normal search page instead
                    data = None
                    break
                raise
        if data is None:
            use_page = True
            items = search_page(op, base, domain, query, order, page, clothes)
            found += items
            log(f"page {page}: {len(items)}")
            if len(items) < 20:
                break
            time.sleep(PAUSE)
            continue
        items = data.get("items") or []
        if not items and page == 1:        # nothing back: keep Vinted's reply, and double-check on the normal page
            dump = Path(__file__).resolve().parent / "vinted_results" / f"debug_api_{domain}.json"
            dump.parent.mkdir(exist_ok=True)
            dump.write_text(json.dumps(data, indent=1)[:200000], encoding="utf-8")
            log("(0 from the quick way, checking the normal search page)")
            use_page = True
            items = search_page(op, base, domain, query, order, page, clothes)
            found += items
            log(f"page {page}: {len(items)}")
            if len(items) < 20:
                break
            time.sleep(PAUSE)
            continue
        for it in items:
            amount, cur, usd = money(it)
            path = it.get("url") or f"{base}/items/{it.get('id')}"
            found.append({"id": str(it.get("id")), "title": it.get("title") or "", "brand": it.get("brand_title") or "",
                          "size": it.get("size_title") or "", "condition": it.get("status") or "",
                          "price": amount, "currency": cur, "usd": usd, "photo": photo(it),
                          "url": path if path.startswith("http") else base + path, "site": domain})
        log(f"page {page}: {len(items)}")
        if len(items) < PER_PAGE:
            break
        time.sleep(PAUSE)
    return found


def clues(it):
    text = f"{it['title']} {it['brand']}"
    out = [name for pat, name in CUES if re.search(pat, text, re.I)]
    m = TAGS.search(text)
    if m:
        out.append(f"{m.group(1)} tag")
    return out


def page_html(query, how, items, report):
    names = {d: n for d, n, _ in SITES}
    cards = []
    for it in items:
        cl = "".join(f'<span class="c">{html.escape(c)}</span>' for c in it["clues"])
        img = f'<img src="{html.escape(it["photo"])}" loading="lazy" alt="">' if it["photo"] else ""
        usd = f"${it['usd']:,}" if it["usd"] is not None else "?"
        local = f"{it['price']:,.2f} {it['currency']}" if it["price"] is not None else ""
        meta = " · ".join(x for x in (it["brand"], it["size"] and "size " + it["size"], it["condition"]) if x)
        sites = ", ".join(names.get(s, s) for s in it["sites"])
        cards.append(
            f'<a class="card" href="{html.escape(it["url"])}" target="_blank" rel="noopener" data-usd="{it["usd"] or 0}" '
            f'data-n="{it["n"]}" data-cl="{len(it["clues"])}" data-t="{html.escape((it["title"] + " " + meta).lower())}">'
            f'<div class="ph">{img}<b>{usd}</b></div><div class="bd"><div class="t">{html.escape(it["title"])}</div>'
            f'<div class="m">{html.escape(meta)}</div><div class="m">{html.escape(local)}</div><div>{cl}</div>'
            f'<div class="m w">Vinted {html.escape(sites)}</div></div></a>')
    rep = " · ".join(f"{names[d]}: {html.escape(v)}" for d, v in report.items())
    return f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Vinted: {html.escape(query)}</title><style>
:root{{color-scheme:light dark;--bg:light-dark(#fbfbf8,#111);--ink:light-dark(#111,#eee);--mute:light-dark(#666,#aaa);--card:light-dark(#fff,#1b1b1b);--line:light-dark(#ddd,#333);--hot:#ff4f00}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 system-ui,sans-serif;padding:20px max(4vw,14px)}}
h1{{margin:0;font-size:clamp(26px,4vw,40px)}}.sub{{color:var(--mute);margin:4px 0 14px}}
.bar{{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-bottom:14px}}input,select{{font:15px system-ui;padding:7px;border:1px solid var(--line);background:var(--card);color:var(--ink)}}
#g{{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:12px}}
.card{{background:var(--card);border:1px solid var(--line);color:inherit;text-decoration:none;display:flex;flex-direction:column}}.card:hover{{border-color:var(--ink)}}
.ph{{aspect-ratio:4/5;position:relative;background:var(--line);overflow:hidden}}.ph img{{width:100%;height:100%;object-fit:cover}}
.ph b{{position:absolute;left:0;bottom:0;background:var(--hot);color:#fff;padding:3px 8px;font-size:18px}}
.bd{{padding:8px 10px 10px;display:flex;flex-direction:column;gap:3px;flex:1}}.t{{font-weight:700}}.m{{font-size:13px;color:var(--mute)}}.w{{margin-top:auto}}
.c{{display:inline-block;font-size:12px;border:1.5px solid var(--hot);padding:0 5px;margin:2px 3px 0 0;font-weight:600}}
@media(max-width:560px){{#g{{grid-template-columns:repeat(2,minmax(0,1fr))}}}}
</style></head><body>
<h1>{html.escape(query)}</h1>
<div class="sub">{len(items):,} listings from every Vinted site group, {html.escape(how)}. Searched {datetime.now():%d %b %Y %H:%M}. Prices in US dollars are approximate. {rep}</div>
<div class="bar"><input id="f" placeholder="Filter" type="search"> $<input id="lo" type="number" placeholder="min" style="width:6em"> to <input id="hi" type="number" placeholder="max" style="width:6em">
<label><input id="cl" type="checkbox"> vintage clues only</label>
<select id="s"><option value="p">Price high-low</option><option value="l">Price low-high</option><option value="n">As found</option></select> <span id="c"></span></div>
<div id="g">{''.join(cards)}</div>
<script>
const g=document.getElementById("g"),cs=[...g.children],$=i=>document.getElementById(i);
function go(){{const f=$("f").value.toLowerCase(),lo=+$("lo").value||0,hi=+$("hi").value||1e12,cl=$("cl").checked,s=$("s").value;let n=0;
cs.sort((a,b)=>s==="p"?b.dataset.usd-a.dataset.usd:s==="l"?a.dataset.usd-b.dataset.usd:a.dataset.n-b.dataset.n).forEach(c=>{{const u=+c.dataset.usd,ok=c.dataset.t.includes(f)&&u>=lo&&u<=hi&&(!cl||+c.dataset.cl>0);c.hidden=!ok;n+=ok;g.appendChild(c)}});$("c").textContent=n+" shown"}}
["f","lo","hi","cl","s"].forEach(i=>$(i).addEventListener("input",go));go();
</script></body></html>"""


def ask(prompt, default=""):
    try:
        v = input(prompt).strip()
    except EOFError:
        v = ""
    return v or default


def main():
    print(f"Vinted finder version {VERSION}\n")
    query = " ".join(sys.argv[1:]).strip() or ask("What should I search Vinted for? ")
    if not query:
        print("Nothing to search for.")
        return
    interactive = len(sys.argv) <= 1
    load_chrome()
    pages = int(ask("How many pages per site (1-10) [3]: ", "3")) if interactive else 3
    pages = max(1, min(10, pages))
    order, how = ORDERS[ask("Order: 1 priciest, 2 newest, 3 cheapest, 4 relevant [1]: ", "1") if interactive else "1"]
    clothes = ask("Clothing only? (y/n) [y]: ", "y").lower() != "n" if interactive else True
    print(f"\nSearching every Vinted site for “{query}” ({how}, up to {pages} page(s) each)...\n")
    merged, report, n = {}, {}, 0
    for domain, name, _ in SITES:
        print(f"  {name:<16}", end="", flush=True)
        try:
            got = search_site(domain, query, order, pages, clothes, lambda s: print(" " + s, end="", flush=True))
            report[domain] = f"{len(got)} found"
            print(f"  -> {len(got)} listings")
        except ssl.SSLError as e:
            print("\n\nYour Python can't check website certificates yet. On a Mac: open Applications > Python 3.x and "
                  "double-click “Install Certificates.command”, then run this again.\n", e)
            report[domain] = "certificate error"
            break
        except Blocked as e:
            report[domain] = str(e)
            print(f"  -> {e}. Try again later, or with fewer pages.")
            continue
        except Exception as e:
            report[domain] = f"failed ({type(e).__name__})"
            print(f"  -> failed: {e}")
            continue
        for it in got:
            had = merged.get(it["id"])
            if had:
                if it["site"] not in had["sites"]:
                    had["sites"].append(it["site"])
            else:
                it["sites"], it["n"], it["clues"] = [it["site"]], n, clues(it)
                merged[it["id"]] = it
                n += 1
        time.sleep(PAUSE)
    items = sorted(merged.values(), key=lambda x: -(x["usd"] or 0))
    out = Path(__file__).resolve().parent / "vinted_results"
    out.mkdir(exist_ok=True)
    stem = re.sub(r"[^a-z0-9]+", "_", query.lower()).strip("_")[:50] or "search"
    stem = f"{stem}_{datetime.now():%Y%m%d_%H%M}"
    (out / f"{stem}.json").write_text(json.dumps({"query": query, "order": order, "report": report, "items": items},
                                                 ensure_ascii=False, indent=1), encoding="utf-8")
    page = out / f"{stem}.html"
    page.write_text(page_html(query, how, items, report), encoding="utf-8")
    print(f"\n{len(items):,} different listings. Saved:\n  {page}\n  {out / (stem + '.json')}")
    if items:
        webbrowser.open(page.as_uri())
    if interactive:
        ask("\nPress Enter to close.")


if __name__ == "__main__":
    main()

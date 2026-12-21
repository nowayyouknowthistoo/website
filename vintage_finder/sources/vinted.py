"""Vinted newest listings, read from each country's normal search page.

Reads the same search page a browser shows. If a country only sends a bot check instead, it tries Vinted's
results API with the visitor cookie from the homepage (that also gives each photo's upload time). Each country
site is its own source ("vinted-uk", "vinted-de", ...); listing numbers are shared, so the same listing found on
two country sites counts once.
"""

import html
import json
import re
import threading
import time
from urllib.parse import urlencode

from .. import config
from ..net import HEADERS, SiteError

# loop name -> (domain, label, currency, countries it covers)
COUNTRIES = {
    "vinted-us": ("com", "USA", "USD"),
    "vinted-uk": ("co.uk", "UK", "GBP"),
    "vinted-de": ("de", "EU West", "EUR"),
    "vinted-cz": ("cz", "EU Central", "CZK"),
    "vinted-dk": ("dk", "Nordic", "DKK"),
    "vinted-ie": ("ie", "Ireland", "EUR"),
    "vinted-pt": ("pt", "Portugal", "EUR"),
    "vinted-gr": ("gr", "Greece", "EUR"),
    "vinted-au": ("com.au", "Australia", "AUD"),
}
# units of each currency per US dollar (approximate)
PER_USD = {"USD": 1, "EUR": 0.926, "GBP": 0.75, "CZK": 22.6, "DKK": 6.92, "AUD": 1.52, "PLN": 3.95, "SEK": 10.6}
CLOTHES = ["5", "1904"]  # men's and women's clothing


def _attr(tag, name):
    m = re.search(r"\s" + name + r'="([^"]*)"', tag)
    return html.unescape(m.group(1)) if m else ""


def _from_alt(alt):
    """'TITLE, brand: B, condition: C, size: S, 9.00 $, 10.15 $' -> title, brand, condition, size, price"""
    m = re.search(r",\s*([\d.,]+)\s*[^\d,]+,\s*[\d.,]+\s*[^\d,]+$", alt) or re.search(r",\s*([\d.,]+)\s*[^\d,]+$", alt)
    head = alt[:m.start()] if m else alt
    fields = dict((k.lower(), v.strip()) for k, v in re.findall(r", (brand|condition|size): ([^,]+)", head))
    cut = re.search(r", (?:brand|condition|size): ", head)
    price = None
    if m:
        try:
            price = float(m.group(1).replace(",", ""))
        except ValueError:
            pass
    return ((head[:cut.start()] if cut else head).strip(), fields.get("brand", ""), fields.get("condition", ""),
            fields.get("size", ""), price)


def _item(base, iid, title, brand, cond, size, amount, cur, image, path, loop="vinted"):
    path = (path or f"/items/{iid}").split("?")[0]
    usd = round(amount / PER_USD[cur], 2) if amount is not None and cur in PER_USD else None
    return {"site": loop, "id": str(iid), "local_price": amount, "currency": cur, "url": path if path.startswith("http") else base + path,
            "title": title, "price": usd, "was": None, "brand": brand, "size": size, "image": image,
            "desc": cond}


def parse(page, domain="com", cur="USD", loop=None):
    """Listings on a Vinted search page. Reads the photo tags whatever order their parts are in, and falls
    back to the listing data Vinted embeds in the page for its own scripts."""
    base = f"https://www.vinted.{domain}"
    loop = loop or next((k for k, v in COUNTRIES.items() if v[0] == domain), "vinted")
    out, seen, links = [], set(), {}
    for tag in re.findall(r"<a\b[^>]*product-item-id-\d+--overlay-link[^>]*>", page):
        links[re.search(r"product-item-id-(\d+)--", tag).group(1)] = _attr(tag, "href")
    for tag in re.findall(r"<img\b[^>]*product-item-id-\d+--image--img[^>]*>", page):
        iid = re.search(r"product-item-id-(\d+)--", tag).group(1)
        alt = _attr(tag, "alt")
        if iid in seen or not alt:
            continue
        seen.add(iid)
        title, brand, cond, size, amount = _from_alt(alt)
        out.append(_item(base, iid, title, brand, cond, size, amount, cur, _attr(tag, "src"), links.get(iid), loop))
    if out:
        return out
    once = re.sub(r'\\(["\\/])', r"\1", page)  # the same data with one layer of script escaping removed
    for text in (page, once):
        for m in re.finditer(r'\{"id":\s*(\d{6,}),\s*"title":\s*"((?:[^"\\]|\\.)*)"', text):
            iid = m.group(1)
            if iid in seen:
                continue
            chunk = text[m.start(): m.start() + 4000]
            nxt = re.search(r'\{"id":\s*\d{6,},\s*"title":', chunk[10:])
            if nxt:
                chunk = chunk[:nxt.start() + 10]
            amt = re.search(r'"price":\s*\{"amount":\s*"([\d.]+)",\s*"currency_code":\s*"([A-Z]{3})"', chunk)
            if not amt:
                continue
            seen.add(iid)
            try:
                title = json.loads('"' + m.group(2) + '"')
            except ValueError:
                title = m.group(2)
            grab = lambda pat: (re.search(pat, chunk) or [None, ""])[1]
            out.append(_item(base, iid, title, grab(r'"brand_title":\s*"([^"]*)"'), grab(r'"status":\s*"([^"]*)"'),
                             grab(r'"size_title":\s*"([^"]*)"'), float(amt.group(1)), amt.group(2),
                             grab(r'"url":\s*"(https://images[^"]+)"'),
                             grab(r'"url":\s*"(https://www\.vinted\.[^"]+/items/[^"]+)"') or None, loop))
            ts = re.search(r'"timestamp":\s*(\d{10})', chunk)
            if ts:
                out[-1]["photo_at"] = float(ts.group(1))
    return out


def search_url(q, domain="com", cur="USD", page=1):
    params = [("search_text", q)] + [("catalog[]", c) for c in CLOTHES] + [("currency", cur), ("order", "newest_first")]
    if page > 1:
        params.append(("page", page))
    return f"https://www.vinted.{domain}/catalog?" + urlencode(params)


_pace = {"next": 0.0}
_pace_lock = threading.Lock()


def _wait_turn():
    """All Vinted countries together make at most one request every config.VINTED_ANY_GAP_SECONDS."""
    with _pace_lock:
        now = time.time()
        start = max(now, _pace["next"])
        _pace["next"] = start + config.VINTED_ANY_GAP_SECONDS
    if start > now:
        time.sleep(start - now)


def api_url(q, domain="com", cur="USD", page=1):
    params = [("search_text", q), ("catalog_ids", ",".join(CLOTHES)), ("order", "newest_first"), ("page", page),
              ("per_page", 96), ("currency", cur)]
    return f"https://www.vinted.{domain}/api/v2/catalog/items?" + urlencode(params)


def parse_api(j, domain="com", cur="USD", loop=None):
    """Vinted's results API: {"items": [{"id", "title", "price": {"amount", "currency_code"}, "photo": {...}}]}"""
    base = f"https://www.vinted.{domain}"
    loop = loop or next((k for k, v in COUNTRIES.items() if v[0] == domain), "vinted")
    out = []
    for it in (j or {}).get("items") or []:
        if not isinstance(it, dict) or not it.get("id"):
            continue
        pr = it.get("price")
        amount, c = None, cur
        if isinstance(pr, dict):
            amount, c = pr.get("amount"), pr.get("currency_code") or cur
        elif pr is not None:
            amount, c = pr, it.get("currency") or cur
        try:
            amount = float(amount) if amount is not None else None
        except (TypeError, ValueError):
            amount = None
        photo = it.get("photo") or {}
        row = _item(base, it["id"], str(it.get("title") or ""), str(it.get("brand_title") or ""),
                    str(it.get("status") or ""), str(it.get("size_title") or ""), amount, c,
                    photo.get("url") or "", it.get("url") or it.get("path"), loop)
        ts = (photo.get("high_resolution") or {}).get("timestamp")
        if isinstance(ts, (int, float)):
            row["photo_at"] = float(ts)
        out.append(row)
    return out


def search(q, s, loop="vinted-us", page=1):
    domain, _, cur = COUNTRIES[loop]
    if not getattr(s, "_vinted_ready", False):  # visit the homepage once per session for Vinted's visitor cookie
        _wait_turn()
        r = s.get(f"https://www.vinted.{domain}/", headers=HEADERS, timeout=25)
        SiteError.check(r, f"Vinted {domain}")
        try:
            s._vinted_ready = True
        except AttributeError:
            pass
    _wait_turn()
    r = s.get(search_url(q, domain, cur, page), headers=HEADERS, timeout=25)
    problem = None
    try:
        SiteError.check(r, f"Vinted {domain}")
        items = parse(r.text, domain, cur, loop)
        if items:
            return items
        SiteError.check_page(r.text, f"Vinted {domain}", "product-item-id")
        if "product-item-id" in r.text:
            return []  # a real empty search
    except SiteError as e:
        if not e.blocked:
            raise
        problem = e
    # The page was a bot check (or empty for no clear reason): try the results API before giving up
    _wait_turn()
    try:
        r2 = s.get(api_url(q, domain, cur, page), headers={**HEADERS, "Accept": "application/json"}, timeout=25)
        if getattr(r2, "status_code", 200) == 200:
            items = parse_api(r2.json(), domain, cur, loop)
            if items or not problem:
                return items
    except (ValueError, AttributeError):
        pass
    except SiteError:
        pass
    if problem:
        raise problem
    return []

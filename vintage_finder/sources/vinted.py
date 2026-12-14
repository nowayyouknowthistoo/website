"""Vinted newest listings, read from each country's normal search page.

Vinted closed its old results API (/api/v2/catalog/items now answers "page doesn't exist"), so this reads the
same search page a browser shows. Each country site runs as its own site loop ("vinted-uk", "vinted-de", ...).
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


def _item(base, iid, title, brand, cond, size, amount, cur, image, path):
    path = (path or f"/items/{iid}").split("?")[0]
    usd = round(amount / PER_USD[cur], 2) if amount is not None and cur in PER_USD else None
    return {"site": "vinted", "id": str(iid), "url": path if path.startswith("http") else base + path,
            "title": title, "price": usd, "was": None, "brand": brand, "size": size, "image": image,
            "desc": cond}


def parse(page, domain="com", cur="USD"):
    """Listings on a Vinted search page. Reads the photo tags whatever order their parts are in, and falls
    back to the listing data Vinted embeds in the page for its own scripts."""
    base = f"https://www.vinted.{domain}"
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
        out.append(_item(base, iid, title, brand, cond, size, amount, cur, _attr(tag, "src"), links.get(iid)))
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
                             grab(r'"url":\s*"(https://www\.vinted\.[^"]+/items/[^"]+)"') or None))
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


def search(q, s, loop="vinted-us", page=1):
    domain, _, cur = COUNTRIES[loop]
    if not getattr(s, "_vinted_ready", False):  # visit the homepage once per session for Vinted's visitor cookie
        _wait_turn()
        r = s.get(f"https://www.vinted.{domain}/", headers=HEADERS, timeout=30)
        SiteError.check(r, f"Vinted {domain}")
        try:
            s._vinted_ready = True
        except AttributeError:
            pass
    _wait_turn()
    r = s.get(search_url(q, domain, cur, page), headers=HEADERS, timeout=30)
    SiteError.check(r, f"Vinted {domain}")
    items = parse(r.text, domain, cur)
    if not items:
        SiteError.check_page(r.text, f"Vinted {domain}", "product-item-id")
    return items

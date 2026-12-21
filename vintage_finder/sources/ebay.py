"""eBay newest listings.

With a free eBay developer key (EBAY_CLIENT_ID / EBAY_CLIENT_SECRET in the environment) this uses
eBay's official Browse API, the fastest and most reliable option. Without one it reads the
public search page.
"""

import base64
import html
import os
import re
import time
from urllib.parse import quote

from ..net import HEADERS, SiteError

_token = {"value": None, "expires": 0}


def keys():
    """eBay developer keys: EBAY_CLIENT_ID / EBAY_CLIENT_SECRET, or ebay_keys.txt (two lines) in the app folder."""
    cid, secret = os.environ.get("EBAY_CLIENT_ID", ""), os.environ.get("EBAY_CLIENT_SECRET", "")
    if not (cid and secret):
        try:
            lines = [x.strip() for x in open("ebay_keys.txt").read().splitlines() if x.strip() and not x.startswith("#")]
            cid, secret = (lines + ["", ""])[:2]
        except OSError:
            pass
    return (cid, secret) if cid and secret else None


def _api_token(s):
    if _token["value"] and time.time() < _token["expires"] - 60:
        return _token["value"]
    cid, secret = keys()
    r = s.post("https://api.ebay.com/identity/v1/oauth2/token",
               headers={"Authorization": "Basic " + base64.b64encode(f"{cid}:{secret}".encode()).decode(),
                        "Content-Type": "application/x-www-form-urlencoded"},
               data="grant_type=client_credentials&scope=https%3A%2F%2Fapi.ebay.com%2Foauth%2Fapi_scope",
               timeout=30)
    if r.status_code in (400, 401):
        raise SiteError("eBay didn't accept the keys in ebay_keys.txt (check both lines)")
    SiteError.check(r, "eBay API")
    j = r.json()
    _token.update(value=j["access_token"], expires=time.time() + j["expires_in"])
    return _token["value"]


def _api_search(q, s, page=1):
    r = s.get("https://api.ebay.com/buy/browse/v1/item_summary/search",
              params={"q": q, "sort": "newlyListed", "limit": 200, "offset": (page - 1) * 200,
                      "category_ids": "11450"},  # clothing
              headers={"Authorization": f"Bearer {_api_token(s)}", "X-EBAY-C-MARKETPLACE-ID": "EBAY_US"},
              timeout=30)
    if r.status_code == 401:
        _token["value"] = None  # expired: get a new one next time
    SiteError.check(r, "eBay API")
    out = []
    for it in r.json().get("itemSummaries", []):
        if not it.get("itemId") or not it.get("itemWebUrl"):
            continue
        try:
            price = float(it["price"]["value"])
        except (KeyError, TypeError, ValueError):
            price = None
        out.append({
            "site": "ebay", "id": it["itemId"], "url": it["itemWebUrl"].split("?")[0], "title": it.get("title", ""),
            "price": price, "was": None,
            "brand": "", "size": "", "image": (it.get("image") or {}).get("imageUrl", ""),
            "desc": it.get("condition", ""), "listed_at": it.get("itemCreationDate"),
        })
    return out


def parse(page: str) -> list[dict]:
    """Public search page; handles both the s-item and newer s-card layouts."""
    out, seen = [], set()
    for block in re.split(r'<li[^>]+class="[^"]*\bs-(?:item|card)\b', page)[1:]:
        m = re.search(r'href="(https://www\.ebay\.com/itm/(\d+))', block)
        if not m or m.group(2) in seen:
            continue
        seen.add(m.group(2))
        title = re.search(r'class="[^"]*(?:s-item__title|s-card__title)[^"]*"[^>]*>(?:<[^>]+>)*([^<]{5,})', block)
        if not title or "Shop on eBay" in title.group(1):
            continue
        price = re.search(r"\$([\d,]+\.\d\d)", block)
        img = re.search(r'<img[^>]+(?:src|data-src)="(https://i\.ebayimg\.com/[^"]+)"', block)
        out.append({
            "site": "ebay", "id": m.group(2), "url": m.group(1), "title": html.unescape(title.group(1)).strip(),
            "price": float(price.group(1).replace(",", "")) if price else None, "was": None,
            "brand": "", "size": "", "image": img.group(1) if img else "",
        })
    return out


def parse_rss(xml: str) -> list[dict]:
    """eBay's search feed (&_rss=1): <item><title><link><pubDate><description with the photo and price>."""
    from email.utils import parsedate_to_datetime
    out, seen = [], set()
    for block in re.findall(r"<item>(.*?)</item>", xml or "", re.S):
        get = lambda tag: html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", (re.search(
            rf"<{tag}>(.*?)</{tag}>", block, re.S) or [None, ""])[1])).strip()
        link = get("link")
        m = re.search(r"/itm/(?:[^/?]+/)?(\d{9,})", link)
        if not m or m.group(1) in seen:
            continue
        seen.add(m.group(1))
        desc = get("description")
        price = re.search(r"\$([\d,]+\.\d\d)", desc)
        img = re.search(r'<img[^>]+src=["\']([^"\']+)', desc)
        try:
            when = parsedate_to_datetime(get("pubDate")).isoformat()
        except (TypeError, ValueError):
            when = None
        out.append({"site": "ebay", "id": m.group(1), "url": f"https://www.ebay.com/itm/{m.group(1)}",
                    "title": get("title"), "price": float(price.group(1).replace(",", "")) if price else None,
                    "was": None, "brand": "", "size": "", "image": img.group(1) if img else "", "listed_at": when})
    return out


def search(q, s, page=1):
    if keys():
        return _api_search(q, s, page)
    more = f"&_pgn={page}" if page > 1 else ""
    base = f"https://www.ebay.com/sch/i.html?_nkw={quote(q)}&_sop=10&_ipg=240{more}"
    problem = None
    try:
        r = s.get(base, headers=HEADERS, timeout=25)
        SiteError.check(r, "eBay")
        items = parse(r.text)
        if items:
            return items
        SiteError.check_page(r.text, "eBay", "/itm/")
        return []  # a real empty search
    except SiteError as e:
        if not e.blocked:
            raise
        problem = e
    # The search page was blocked: eBay's search feed is a lighter page that's often still allowed
    r = s.get(base + "&_rss=1", headers=HEADERS, timeout=25)
    if getattr(r, "status_code", 0) == 200:
        items = parse_rss(r.text)
        if items or "<rss" in r.text[:500]:
            return items
    raise SiteError(f"{problem} (free eBay keys in ebay_keys.txt fix this)", blocked=True)

"""Depop search results, newest first.

First tries the results feed Depop's own web page loads (more results per page, more pages, and listing dates),
then falls back to reading the search page itself (first page only).
"""

import html
import re
from urllib.parse import quote

from ..net import HEADERS, SiteError


def search_url(q):
    return f"https://www.depop.com/search/?q={quote(q)}&sort=newlyListed"


def parse(page: str) -> list[dict]:
    # Depop's cards: <li class="...listItem"> until Dec 2026, then <div data-product-card="true">
    marker = r'<li class="[^"]*listItem' if re.search(r'<li class="[^"]*listItem', page) else r'data-product-card="true"'
    out, seen = [], set()
    for li in re.split(marker, page)[1:]:
        m = re.search(r'href="(/products/([^"/?]+)/?)"', li)
        if not m or m.group(2) in seen:
            continue
        slug = m.group(2)
        seen.add(slug)
        texts = [html.unescape(t).strip() for t in re.findall(r">([^<>]+)<", li)]
        texts = [t for t in texts if t and not t.startswith(("(min", "M21"))]
        prices = [float(p.replace(",", "")) for p in re.findall(r"\$([\d,]+\.\d\d)", " ".join(texts))]
        words = [t for t in texts if not t.startswith("$") and not re.fullmatch(r"-?\d+%", t)]
        img = re.search(r'src="(https://media-photos\.depop\.com/[^"]+?/P0\.jpg)"', li) or \
            re.search(r'<img[^>]+src="(https://media-photos\.depop\.com/[^"]+)"', li)
        alt = re.search(r'<img alt="([^"]+)"', li)
        # The slug is "<seller>-<first words of the description>-<hash>": the best title Depop gives us.
        parts = slug.split("-")
        title = " ".join(parts[1:-1]) if len(parts) > 2 and re.fullmatch(r"[0-9a-f]{4}", parts[-1]) else " ".join(parts[1:])
        out.append({
            "site": "depop", "id": slug, "url": "https://www.depop.com" + m.group(1).rstrip("/") + "/",
            "title": title or slug, "price": min(prices) if prices else None,
            "was": max(prices) if len(prices) > 1 else None,
            "brand": words[0] if words else "", "size": words[1] if len(words) > 1 else "",
            "image": img.group(1) if img else "", "desc": html.unescape(alt.group(1)) if alt else "",
        })
    return out


API = "https://webapi.depop.com/api/v3/search/products/"


def api_params(q, cursor=None):
    p = {"what": q, "sort": "newlyListed", "itemsPerPage": 48, "country": "us", "currency": "USD",
         "from": "in_country_search"}
    if cursor:
        p["cursor"] = cursor
    return p


def _first(d, pred, depth=0):
    """First value anywhere inside d (dicts/lists) for which pred(key, value) is true."""
    if depth > 5:
        return None
    items = d.items() if isinstance(d, dict) else enumerate(d) if isinstance(d, list) else []
    for k, v in items:
        if pred(str(k), v):
            return v
    for k, v in items if isinstance(d, dict) else enumerate(d) if isinstance(d, list) else []:
        if isinstance(v, (dict, list)):
            got = _first(v, pred, depth + 1)
            if got is not None:
                return got
    return None


def _money(v):
    try:
        return float(str(v).replace(",", ""))
    except (TypeError, ValueError):
        return None


def parse_api(j):
    """Depop's feed: {"products": [...], "meta": {"cursor": ...}} (field names vary between versions, so this
    looks for them loosely). Returns (listings, next cursor or None)."""
    if not isinstance(j, dict):
        return [], None
    rows = j.get("products") or j.get("objects") or j.get("items") or []
    out = []
    for p in rows if isinstance(rows, list) else []:
        if not isinstance(p, dict) or not p.get("slug"):
            continue
        slug = str(p["slug"])
        price = p.get("price") if isinstance(p.get("price"), dict) else {}
        now = _money(price.get("discounted_price_amount") or price.get("discountedPriceAmount")
                     or price.get("price_amount") or price.get("priceAmount")
                     or _first(price, lambda k, v: "amount" in k.lower() and _money(v) is not None))
        full = _money(price.get("price_amount") or price.get("priceAmount"))
        image = _first(p, lambda k, v: isinstance(v, str) and "media-photos.depop.com" in v) or ""
        when = _first(p, lambda k, v: isinstance(v, str) and re.search(r"date|created|listed", k, re.I)
                      and re.match(r"\d{4}-\d\d-\d\d", v))
        sizes = p.get("sizes") or []
        size = ", ".join(str(x.get("name") if isinstance(x, dict) else x) for x in sizes) if isinstance(sizes, list) else ""
        parts = slug.split("-")
        title = (p.get("description") or p.get("title") or
                 (" ".join(parts[1:-1]) if len(parts) > 2 and re.fullmatch(r"[0-9a-f]{4}", parts[-1]) else " ".join(parts[1:])))
        out.append({
            "site": "depop", "id": slug, "url": f"https://www.depop.com/products/{slug}/",
            "title": str(title or slug)[:300], "price": now, "was": full if full and now and full > now else None,
            "brand": str(p.get("brand_name") or p.get("brandName") or p.get("brand") or ""),
            "size": size, "image": image, "desc": str(p.get("description") or "")[:500],
            "listed_at": when, "number": p.get("id") if isinstance(p.get("id"), int) else None,
        })
    meta = j.get("meta") if isinstance(j.get("meta"), dict) else {}
    cursor = j.get("cursor") or meta.get("cursor")
    more = j.get("has_more", meta.get("hasMore", meta.get("has_more", bool(cursor))))
    return out, (cursor if more and cursor else None)


def search(q, s, page=1, state=None):
    """state carries Depop's "next page" cursor between pages of the same search."""
    state = state if state is not None else {}
    if page > 1 and not state.get("cursor"):
        return []
    if not state.get("feed_failed"):
        try:
            r = s.get(API, params=api_params(q, state.get("cursor") if page > 1 else None),
                      headers={**HEADERS, "Accept": "application/json", "Referer": "https://www.depop.com/"},
                      timeout=25)
            if getattr(r, "status_code", 0) == 200:
                items, state["cursor"] = parse_api(r.json())
                if items or page > 1:
                    return items
        except Exception:  # blocked, changed or unreachable: the search page below is the fallback
            if page > 1:
                raise
        state["feed_failed"] = True
    if page > 1:  # the search page only shows the first results
        return []
    r = s.get(search_url(q), headers=HEADERS, timeout=25)
    SiteError.check(r, "Depop")
    items = parse(r.text)
    if not items:
        SiteError.check_page(r.text, "Depop", "/products/")
    return items

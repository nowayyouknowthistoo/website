"""Mercari (USA) search results, newest first, read from the search page. Mercari Japan isn't searched."""

import html
import re
from urllib.parse import quote

from ..net import HEADERS, SiteError


def search_url(q, page=1):
    return f"https://www.mercari.com/search/?keyword={quote(q)}&sortBy=2&status=on_sale" + (f"&page={page}" if page > 1 else "")


def parse(page: str) -> list[dict]:
    out, seen = [], set()
    for chunk in re.split(r'(?=<div[^>]+data-itemprice=")', page or "")[1:]:
        m = re.search(r'href="(/us/item/(m\d+)/?)"', chunk)
        if not m or m.group(2) in seen:
            continue
        iid = m.group(2)
        seen.add(iid)
        cents = re.search(r'data-itemprice="(\d+)"', chunk)
        name = re.search(r'data-testid="ItemName"[^>]*>([^<]+)<', chunk) or re.search(r'<img[^>]+title="([^"]+)"', chunk)
        img = re.search(r'src="(https://u-mercari-images\.mercdn\.net/photos/[^"]+)"', chunk)
        when = re.search(r"_=(\d{10})", img.group(1)) if img else None
        brand = re.search(r'data-brand="([^"]*)"', chunk)
        size = re.search(r'data-size="([^"]*)"', chunk)
        status = re.search(r'data-itemstatus="([^"]*)"', chunk)
        image = html.unescape(img.group(1)) if img else ""
        image = re.sub(r"width=\d+", "width=480", image)
        out.append({"site": "mercari", "id": iid, "url": f"https://www.mercari.com/us/item/{iid}/",
                    "title": html.unescape(name.group(1)).strip() if name else iid,
                    "price": int(cents.group(1)) / 100 if cents else None, "was": None,
                    "brand": html.unescape(brand.group(1)) if brand else "",
                    "size": html.unescape(size.group(1)) if size else "", "image": image,
                    "desc": "sold" if status and status.group(1) != "on_sale" else "",
                    "updated_at": float(when.group(1)) if when else None})
    return out


def search(q, s, page=1):
    r = s.get(search_url(q, page), headers=HEADERS, timeout=25)
    SiteError.check(r, "Mercari")
    items = parse(r.text)
    if not items:
        SiteError.check_page(r.text, "Mercari", "data-itemprice")
    return items

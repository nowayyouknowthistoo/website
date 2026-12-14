"""Depop search results (newest first), parsed from the search page."""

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


def search(q, s, page=1):
    if page > 1:  # Depop loads further results with its own scripts; only the first page can be read
        return []
    r = s.get(search_url(q), headers=HEADERS, timeout=30)
    SiteError.check(r, "Depop")
    items = parse(r.text)
    if not items:
        SiteError.check_page(r.text, "Depop", "/products/")
    return items

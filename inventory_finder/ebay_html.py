"""Parse eBay search result pages fetched as HTML (TinyFish fetch_content, include_selectors ["ul.srp-results"]).

Each result is an <li class="s-card" data-listingid=...>: title in the image alt, photo in data-defer-load (s-l500),
then price, shipping, location and "Listed 10m ago" / "Listed 3h ago" (or a date such as "Dec-09 10:22" for older
listings). age_hours() turns that into hours since listing; None when it can't tell.
"""
import html
import re
from datetime import date, datetime

MONTHS = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}


def age_hours(listed, now):
    m = re.search(r"Listed (\d+)\s*([mhd])", listed or "")
    if m:
        return int(m.group(1)) * {"m": 1 / 60, "h": 1, "d": 24}[m.group(2)]
    m = re.search(r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)-(\d{1,2})(?: (\d\d):(\d\d))?", listed or "")
    if m:
        d = datetime(now.year, MONTHS[m.group(1)], int(m.group(2)), int(m.group(3) or 0), int(m.group(4) or 0))
        if d > now:
            d = d.replace(year=now.year - 1)
        return (now - d).total_seconds() / 3600
    return None


def cards(result):
    url = result.get("url", "")
    host = "ebay.co.uk" if "ebay.co.uk" in url else "ebay.com"
    out = []
    for li in re.split(r"<li ", result.get("text") or "")[1:]:
        iid = re.search(r'data-listingid="(\d+)"', li)
        title = re.search(r'<img alt="([^"]*)"', li)
        if not iid or not title:
            continue
        img = re.search(r'data-defer-load="(https://i\.ebayimg\.com[^"]+)"', li) or \
            re.search(r'src="(https://i\.ebayimg\.com[^"]+)"', li)
        text = re.sub(r"(\s*\|\s*)+", " | ", html.unescape(re.sub(r"<[^>]+>", " | ", li.split(">", 1)[-1])))
        parts = [p.strip() for p in text.split("|") if p.strip()]
        price = next((p for p in parts if re.fullmatch(r"(US )?[$£][\d,]+\.\d\d( to [$£][\d,]+\.\d\d)?", p)), "")
        val = re.search(r"([\d,]+\.\d\d)", price)
        out.append({
            "id": iid.group(1), "url": f"https://www.{host}/itm/{iid.group(1)}",
            "title": html.unescape(title.group(1)).strip(), "image": img.group(1) if img else "",
            "price": float(val.group(1).replace(",", "")) if val else None, "cur": "£" if "£" in price else "$",
            "cond": next((p for p in parts if p in ("Pre-Owned", "New (Other)", "Brand New", "New with tags",
                                                    "Pre-owned", "New with tags")), ""),
            "bids": next((p for p in parts if re.fullmatch(r"\d+ bids?", p)), ""),
            "where": next((p.removeprefix("Located in ").removeprefix("from ") for p in parts
                           if p.startswith("Located in") or p.startswith("from ")), ""),
            "listed": next((p for p in parts if p.startswith("Listed ")
                            or re.fullmatch(r"[A-Z][a-z]{2}-\d{1,2} \d\d:\d\d", p)), ""),
        })
    return out

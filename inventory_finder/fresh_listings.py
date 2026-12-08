"""Fresh Nirvana / Kurt Cobain and Red Hot Chili Peppers listings: Vinted (every country site) and Depop US searched
newest-first on Dec 7 2026, keeping only listings that no earlier page in output/ has shown.

Vinted item ids rise over time, so a listing whose id is above the highest id seen in the Dec 6 crawl (data/crawl2/,
read about 24 hours earlier) is marked "new in the last 24h". Older ids that still turned up near the top of the
newest-first results (relisted or bumped) are kept too, as not seen before. Depop shows no listing date, so Depop
listings are only "not seen before".

Usage: python -m inventory_finder.fresh_listings
Input: data/crawl3/ (saved search pages). Output: output/fresh_listings/index.html + photos/.
"""
import glob
import json
import re
from collections import Counter
from pathlib import Path

from . import bands_all_page as A
from .sprites import build as build_sprites
from .vinted_bands import band_of
from .vinted_parse import parse

OUT = Path("output/fresh_listings")
CRAWL, PREV = "data/crawl3", "data/crawl2"   # this run's pages, and the previous run (sets the 24h cutoff)
DAY = "Dec 7, 2026"
TABS = ["Nirvana", "Red Hot Chili Peppers"]


def cutoff():
    """Highest Vinted item id in the Dec 6 crawl: anything above it was listed after that crawl."""
    top = 0
    for r in A.results(glob.glob(f"{PREV}/*.txt")):
        m = re.search(r"vinted\.([a-z.]+)/", r.get("url", ""))
        if m and r.get("text"):
            top = max([top, *map(int, parse(r["text"], m.group(1)))])
    return top


def rows():
    files = glob.glob(f"{CRAWL}/*.txt")
    old, top = A.shown_before(skip=OUT), cutoff()
    out = []
    for gen in (A.vinted, A.depop):
        for r in gen(files):
            lid = A.listing_id(r["url"])
            if lid in old or A.junk(f"{r['title']} {r.pop('alt', '')}", r["brand"]):
                continue
            bands = [b for b in A.bands_of(r["title"], r["brand"]) if b == "Nirvana"] + \
                [b for b in band_of(r["title"], r["brand"]) if b == "Red Hot Chili Peppers"]
            if not bands:
                continue
            level, notes = A.notes_for(r["title"], r["brand"])
            fresh = r["src"] == "Vinted" and int(lid) > top
            r = {**r, "where": ("NEW in the last 24h · " if fresh else "Not seen before · ") + r["where"]}
            for band in bands:
                out.append({**r, "kind": band, "level": level, "notes": notes, "fresh": fresh})
    out.sort(key=lambda r: (not r["fresh"], -r["usd"]))
    return out


SUB = ("Nirvana / Kurt Cobain and Red Hot Chili Peppers clothing, searched newest-first on __DAY__ on Vinted (all "
       "of its country sites, first 2–8 result pages) and Depop US (newest listings, split by price). Only listings "
       "that weren't on any page I sent you before are here. Each card's last line starts with <b>NEW in the last 24h"
       "</b> (Vinted listing numbers newer than yesterday's crawl) or <i>Not seen before</i> (older listings, including "
       "relisted ones and all of Depop, which shows no date). Nothing is left out for looking modern; the 90s label is "
       "the same as before: <b style=\"color:var(--strong)\">strong</b>, <b style=\"color:var(--maybe)\">possible</b> "
       "or <i>looks modern</i>. Type \"NEW\" in the search box to see only the last 24 hours. Prices are the seller's "
       "price in USD before fees. Tap a photo to open the listing.")


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    build_sprites(data, OUT / "photos", prefix="f")
    for r in data:
        r.pop("image", None)
        r.pop("fresh", None)
    page = Path(__file__).with_name("list_page.html").read_text()
    page = (page.replace("__TITLE__", "Fresh Band Listings").replace("__HEAD__", json.dumps("New Nirvana and Chili Peppers listings: last 24 hours and not seen before"))
            .replace("__SUB__", json.dumps(SUB.replace("__DAY__", DAY))).replace("__KINDS__", json.dumps(["all", *TABS]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    import sys
    # python -m inventory_finder.fresh_listings [--dry] [CRAWL PREV OUT "DAY"] e.g. data/crawl4 data/crawl3 output/fresh_listings_dec8 "Dec 8, 2026"
    args = [a for a in sys.argv[1:] if a != "--dry"]
    if args:
        CRAWL, PREV, OUT, DAY = args[0], args[1], Path(args[2]), args[3]
    d = rows() if "--dry" in sys.argv else main()
    print(len(d), Counter(r["kind"] for r in d), Counter(r["src"] for r in d), Counter(r["level"] for r in d))
    print(sum(1 for r in d if r["where"].startswith("NEW")), "new in 24h;", sum(1 for r in d if r.get("sprite")), "with photos")

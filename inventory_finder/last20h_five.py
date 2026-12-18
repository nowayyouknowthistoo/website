"""Last 20 hours (Dec 17 about 16:30 UTC to Dec 18 12:30 UTC): Nirvana, Kurt Cobain, Red Hot Chili Peppers
(with Flea / Kiedis / Frusciante), Smashing Pumpkins and Soundgarden (data/crawl33). Nothing left out for looking modern.

New = Vinted item id above 11248000000 (about 16:00-16:30 UTC Dec 17, from the ids the Dec 17 crawls read);
for Depop, Poshmark, Mercari and the European sites (no list date shown) a listing no crawl before then showed.

Usage: python -m inventory_finder.last20h_five
Output: output/last20h_five/index.html + photos/.
"""
import glob
import json
import os
import re
from collections import Counter
from pathlib import Path

from . import full_hunt as F
from . import rhcp_nirvana_all as R
from .art_vu_warhol_all import clothing
from .newest_sort import add_new, patch_page, collapse

OUT = Path("output/last20h_five")
CUT = 11248000000
BEFORE = 1797525000  # 2026-12-17 16:30 UTC
BANDS = R.BANDS[:4] + [
    ("Smashing Pumpkins", r"smashing pumpkins?|siamese dream|mellon ?collie|billy corgan|\bgish\b|zero.*(corgan|pumpkins)"),
    ("Soundgarden", r"soundgarden|badmotorfinger|superunknown|chris cornell|louder than love|ultramega"),
]
SUB = ("Everything listed in the last 20 hours (since about 16:30 UTC Dec 17, read at 12:30 UTC Dec 18) for Nirvana, "
       "Kurt Cobain, Red Hot Chili Peppers (with Flea / Kiedis / Frusciante), Smashing Pumpkins and Soundgarden: __N__ "
       "listings. Short and long sleeves, any price, nothing taken out for looking modern, including things you may "
       "already have seen. Vinted: all 9 country sites, newest first, back past the 20-hour mark. Depop, Poshmark and "
       "Mercari US newest first, and the first page of Leboncoin, Kleinanzeigen, Subito, Marktplaats and 2dehands; "
       "those sites show no list date, so a listing counts as new if no crawl before yesterday afternoon showed it. "
       "Sort by newest, highest or lowest price. Prices are the seller's price in USD before fees. Tap a photo to "
       "open the listing.")


def old_urls():
    files = [f for f in glob.glob("data/crawl*/*.txt") if os.path.getmtime(f) < BEFORE]
    return {r["url"] for r in R.gather(files)}


def rows():
    R.NEW, R.OLD = sorted(glob.glob("data/crawl33/*.txt")), []
    R.clothing = clothing
    R.BANDS, R.BAND_RE = BANDS, [(n, re.compile(p, re.I)) for n, p in BANDS]
    seen = old_urls()

    def new(r):
        if r["src"] == "Vinted":
            m = re.search(r"/items/(\d+)", r["url"])
            return bool(m) and int(m.group(1)) > CUT
        return r["url"] not in seen
    # R.OLD is empty, and an empty file list makes the per-site readers fall back to their old archives; those rows
    # come back marked "from an earlier crawl", so drop them.
    d = [r for r in R.rows() if new(r) and not any("earlier crawl" in n for n in r["notes"])]
    return add_new(d, R.NEW)


def main():
    d = rows()
    n = len({r["url"] for r in d})
    F.main(d, OUT, "Last 20 hours: 5 bands", "Last 20 hours: Nirvana, Cobain, RHCP, Smashing Pumpkins, Soundgarden",
           SUB.replace("__N__", f"{n:,}"), prefix="t")
    page = (OUT / "index.html").read_text()
    m = re.search(r",KINDS=(\[[^\]]*\]),DATA=", page)
    order = ["all", R.LS, R.SP, R.OVER, R.UNDER] + [b for b, _ in BANDS]
    have = set(json.loads(m.group(1)))
    page = page[:m.start(1)] + json.dumps([k for k in order if k in have]) + page[m.end(1):]
    (OUT / "index.html").write_text(collapse(patch_page(page)))
    return d


if __name__ == "__main__":
    d = main()
    u = {r["url"]: r for r in d}
    print(len(u), len(d), Counter(r["src"] for r in u.values()).most_common())
    print(Counter(r["kind"] for r in d).most_common())

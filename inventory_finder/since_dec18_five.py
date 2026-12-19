"""Since yesterday's read (Dec 18 12:30 UTC to Dec 19 11:40 UTC): Nirvana, Kurt Cobain, Red Hot Chili Peppers
(with Flea / Kiedis / Frusciante), Smashing Pumpkins and Soundgarden (data/crawl34). Nothing left out for looking modern.

New = Vinted item id above 11255605949 (the newest id the Dec 18 12:30 UTC crawl read);
for Depop, Poshmark, Mercari and the European sites (no list date shown) a listing no earlier crawl showed.

Usage: python -m inventory_finder.since_dec18_five
Output: output/since_dec18_five/index.html + photos/.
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

OUT = Path("output/since_dec18_five")
CUT = 11255605949
BEFORE = 1797680189  # start of this crawl, 2026-12-19 11:36 UTC
BANDS = R.BANDS[:4] + [
    ("Smashing Pumpkins", r"smashing pumpkins?|siamese dream|mellon ?collie|billy corgan|\bgish\b|zero.*(corgan|pumpkins)"),
    ("Soundgarden", r"soundgarden|badmotorfinger|superunknown|chris cornell|louder than love|ultramega"),
]
SUB = ("Everything listed since yesterday's read (12:30 UTC Dec 18) up to 11:40 UTC Dec 19, about 23 hours, for Nirvana, "
       "Kurt Cobain, Red Hot Chili Peppers (with Flea / Kiedis / Frusciante), Smashing Pumpkins and Soundgarden: __N__ "
       "listings. Short and long sleeves, any price, nothing taken out for looking modern, including things you may "
       "already have seen. Vinted: all 9 country sites, newest first, back past yesterday's newest listing. Depop, Poshmark and "
       "Mercari US newest first, and the first page of Leboncoin, Kleinanzeigen, Subito, Marktplaats and 2dehands; "
       "those sites show no list date, so a listing counts as new if no earlier crawl showed it. "
       "Sort by newest, highest or lowest price. Prices are the seller's price in USD before fees. Tap a photo to "
       "open the listing.")


def old_urls():
    files = [f for f in glob.glob("data/crawl*/*.txt") if os.path.getmtime(f) < BEFORE]
    return {r["url"] for r in R.gather(files)}


def rows():
    R.NEW, R.OLD = sorted(glob.glob("data/crawl34/*.txt")), []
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
    F.main(d, OUT, "Since yesterday: 5 bands", "New since yesterday: Nirvana, Cobain, RHCP, Smashing Pumpkins, Soundgarden",
           SUB.replace("__N__", f"{n:,}"), prefix="u")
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

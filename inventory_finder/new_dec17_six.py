"""Overnight / missed, Dec 16 midday to Dec 17 midday: Nirvana, Kurt Cobain, Red Hot Chili Peppers, Soundgarden,
Smashing Pumpkins and Sub Pop (data/crawl28). Nothing left out for looking modern.

New = Vinted item id above the newest id the Dec 16 midday crawl read (11235237123) and not on any earlier page;
for Depop, Poshmark, Mercari and the European sites (no list date shown) a listing no earlier page showed.

Usage: python -m inventory_finder.new_dec17_six "<when>"
Output: output/new_dec17_six/index.html + photos/.
"""
import glob
import json
import re
import sys
from collections import Counter
from pathlib import Path

from . import bands_all_page as A
from . import full_hunt as F
from . import rhcp_nirvana_all as R

OUT = Path("output/new_dec17_six")
CUT = 11235237123
BANDS = R.BANDS[:5] + [
    ("Soundgarden", r"soundgarden|badmotorfinger|superunknown|chris cornell|louder than love|ultramega"),
    ("Smashing Pumpkins", r"smashing pumpkins?|siamese dream|mellon ?collie|billy corgan|\bgish\b|zero.*(corgan|pumpkins)"),
]

SUB = ("Everything newly listed from yesterday midday (Dec 16, about 12:20 UTC) to __WHEN__ for Nirvana, Kurt Cobain, "
       "Red Hot Chili Peppers (with Flea / Kiedis / Frusciante), Soundgarden, Smashing Pumpkins and Sub Pop: __N__ "
       "listings that no earlier page showed. Short and long sleeves, any price, nothing taken out for looking "
       "modern. Vinted: all 9 country sites, newest first, back past yesterday's cutoff. Depop, Poshmark and "
       "Mercari US newest first; Leboncoin, Kleinanzeigen, Subito, Marktplaats and 2dehands first page. Prices are "
       "the seller's price in USD before fees. Tap a photo to open the listing.")


def shown_urls():
    urls = set()
    for f in glob.glob("output/**/index.html", recursive=True):
        if not f.startswith(str(OUT)):
            urls |= set(re.findall(r'"url": ?"([^"]+)"', open(f, errors="ignore").read()))
    return {u.replace("\\/", "/") for u in urls}


def rows():
    R.NEW, R.OLD = sorted(glob.glob("data/crawl28/*.txt")), []
    R.BANDS, R.BAND_RE = BANDS, [(n, re.compile(p, re.I)) for n, p in BANDS]
    ids, urls = A.shown_before(OUT), shown_urls()

    def new(r):
        lid = A.listing_id(r["url"])
        if r["src"] == "Vinted":
            return int(lid) > CUT and lid not in ids
        return r["url"] not in urls and (lid is None or lid not in ids)
    return [r for r in R.rows() if new(r)]


def main(when):
    d = rows()
    n = len({r["url"] for r in d})
    F.main(d, OUT, "Overnight: 6 bands", "New overnight: Nirvana, Cobain, RHCP, Soundgarden, Smashing Pumpkins, Sub Pop",
           SUB.replace("__WHEN__", when).replace("__N__", f"{n:,}"), prefix="o")
    page = (OUT / "index.html").read_text()
    m = re.search(r",KINDS=(\[[^\]]*\]),DATA=", page)
    order = ["all", R.LS, R.SP, R.OVER, R.UNDER] + [b for b, _ in BANDS]
    have = set(json.loads(m.group(1)))
    page = page[:m.start(1)] + json.dumps([k for k in order if k in have]) + page[m.end(1):]
    (OUT / "index.html").write_text(page)
    return d


if __name__ == "__main__":
    d = main(sys.argv[-1])
    u = {r["url"]: r for r in d}
    print(len(u), Counter(r["src"] for r in u.values()).most_common())
    print(Counter(r["kind"] for r in d).most_common())

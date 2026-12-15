"""All time, 90s only, Vinted Greece (vinted.gr): every listing that can ship to Greece for every band searched in
this project, to bundle with orders already going to Greece through the forwarder (data/crawl24, never
data/og_lists).

vinted.gr shows listings from every seller who ships to Greece (Greece, Romania, Croatia and other countries on
Vinted's shared catalog), so nothing is filtered by the seller's country. Same 90s rules as alltime_90s: listings
whose title or tag brand shows a 90s sign are kept; the rest go to the Dropped tabs.

Usage: python -m inventory_finder.greece_alltime_90s "<when>"
Output: output/greece_alltime_90s/index.html + photos/.
"""
import glob
import re
import sys
from collections import Counter
from pathlib import Path

from . import alltime_90s as T
from . import bands90s_hunt as B
from . import fresh24_90s as N
from . import full_hunt2 as F2

OUT = Path("output/greece_alltime_90s")
FILES = sorted(glob.glob("data/crawl24/*.txt"))
SAME = {"Foo Fighters / Dave Grohl", "Hole / Courtney Love", "Morrissey / The Smiths"}

T.SUB = ("Every listing on Vinted Greece (vinted.gr) for every band searched in this project, no time limit, read "
         "__WHEN__. vinted.gr shows every listing that can ship to a Greek address, so sellers in Romania, Croatia "
         "and other countries are included as well as Greek ones; ship to your forwarder's Greek address to bundle "
         "with your orders there. Older listings may have sold since, so open the listing to check. <b>Kept:</b> "
         "listings whose title or tag brand shows a 90s sign. <b>Moved to the Dropped tabs</b> (not in All): "
         "__DROPS__. The tag check reads the title and brand only (it can't see the tag photo), so check the neck tag "
         "before buying. The line under each listing gives the garment and the 90s sign: "
         "<b style=\"color:var(--strong)\">strong</b> or <b style=\"color:var(--maybe)\">possible</b>. Prices are the "
         "seller's price in USD before fees and shipping. Tap a photo to open the listing.")


def setup():
    extra = T._setup()
    have = {n for n, _ in N.MAIN} | {n for n, _ in N.OTHER} | {n for n, _ in extra} | SAME
    extra += [(n, p) for n, p in B.BAND_RE + F2.BAND_RE if n not in have and not have.add(n)]
    N.EXTRA, N.FILES, N.OUT = extra, FILES, OUT
    return extra


T._setup, T.setup, T.OUT, T.FILES = T.setup, setup, OUT, FILES

if __name__ == "__main__":
    d, st = T.main(sys.argv[-1])
    page = (OUT / "index.html").read_text()
    page = page.replace("All time, 90s only: Nirvana, Chili Peppers, Soundgarden, Smashing Pumpkins and bands you may like",
                        "Vinted Greece, all time, 90s only: every band searched").replace("All Time: 90s Only",
                                                                                         "Greece all time 90s")
    (OUT / "index.html").write_text(page)
    print(st)
    print(len(d), Counter(r["kind"] for r in d).most_common())

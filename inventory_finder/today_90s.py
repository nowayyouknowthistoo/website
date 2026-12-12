"""Today so far, 90s only: Vinted listings with an item number past midnight UTC (data/crawl17/cutoff.json, from the
id rate between crawl13 and crawl15) for Nirvana / Kurt Cobain, RHCP, Soundgarden, Smashing Pumpkins, their 90s peers,
the rest of the band list and the added bands (alltime_90s.setup()), plus Depop's newest for the five main bands that
no earlier page showed. Reads data/crawl14, crawl15, crawl16 and crawl17 (crawl17 = everything since crawl15).

Same keep / Dropped rules as fresh24_90s.rows(). Listings an earlier page already showed stay in, marked.

Usage: python -m inventory_finder.today_90s "<when>"
Output: output/today_90s/index.html + photos/.
"""
import glob
import json
import re
import sys
from collections import Counter
from pathlib import Path

from . import alltime_90s as T
from . import fresh24_90s as N
from . import full_hunt as F

OUT = Path("output/today_90s")
CUT = Path("data/crawl17/cutoff.json")
FILES = [f for d in (14, 15, 16, 17) for f in glob.glob(f"data/crawl{d}/*.txt")]

SUB = ("Vinted (every country site for the five main bands; the big four sites, Germany / UK / US / Australia, for the "
       "rest) and Depop US, read __WHEN__: everything listed since midnight UTC today. Vinted listings are dated by "
       "item number; Depop shows no dates, so its newest Nirvana / Cobain / Chili Peppers / Soundgarden / Pumpkins "
       "results that no earlier page showed are included and marked. Listings an earlier page already showed are "
       "marked <i>already on an earlier page</i>; the rest say <i>NOT SEEN BEFORE</i>. Bands: the five main ones, "
       "their 90s peers (Other 90s bands tab), the rest of your list and the bands added last time. <b>Kept:</b> "
       "title or tag brand shows a 90s sign. <b>Moved to the Dropped tabs</b> (not in All): __DROPS__. The tag check "
       "reads the title and brand only (it can't see the tag photo), so check the neck tag before buying. The line "
       "under each listing gives the garment and the 90s sign: <b style=\"color:var(--strong)\">strong</b> or "
       "<b style=\"color:var(--maybe)\">possible</b>. Prices are the seller's price in USD before fees. Tap a photo to "
       "open the listing.")


def main(when):
    T.setup()
    N.ALL_TIME, N.MARK_SEEN, N.TAG = False, True, "Listed today"
    N.FILES, N.CUT, N.OUT = FILES, CUT, OUT
    stats = Counter()
    d = N.rows(stats)
    drops = (f"{stats['printed tag / modern blank / reprint']:,} with a printed tag, tagless or modern blank, reprint or "
             f"2000s date; {stats['modern']:,} modern by brand or title; {stats['no 90s sign']:,} with no 90s sign in "
             f"the title or tag; {stats['not band merch']:,} not band merch, of {stats['new for these bands']:,} "
             f"listings today for these bands")
    F.main(d, OUT, "Today So Far: 90s Only", "Today so far, 90s only: Nirvana, Chili Peppers, Soundgarden, Smashing "
           "Pumpkins and the rest", SUB.replace("__WHEN__", when).replace("__DROPS__", drops), prefix="t")
    page = (OUT / "index.html").read_text()
    m = re.search(r",KINDS=(\[[^\]]*\]),DATA=", page)
    kinds = json.loads(m.group(1))
    page = page.replace("FIRST=DATA.map(r=>!SEEN.has(r.url)",
                        'FIRST=DATA.map(r=>!r.kind.startsWith("Dropped")&&!SEEN.has(r.url)', 1)
    first = ["all", N.LS] + [n for n, _ in N.MAIN] + [N.PEERS]
    new = [k for k in first if k in kinds] + [k for k in kinds if k not in first and not k.startswith(N.DROP)] + \
        sorted(k for k in kinds if k.startswith(N.DROP))
    page = page[:m.start(1)] + json.dumps(new) + page[m.end(1):]
    (OUT / "index.html").write_text(page)
    return d, stats


if __name__ == "__main__":
    d, st = main(sys.argv[-1])
    print(st)
    print(Counter(r["kind"] for r in d).most_common())
    print(Counter(r["where"].split(" · ")[0] for r in d if not r["kind"].startswith(N.DROP)))

"""Overnight: since the Dec 14 evening page (Dec 14 20:50 UTC) to Dec 15 11:20 UTC, every app, 90s only. Same apps,
bands and rules as allapps_2days_90s; reads data/crawl23 (Dec 15 11:18-11:36 UTC).

Coverage: Vinted all 9 sites for the five main bands, Germany/Portugal/UK/US/Australia for the grunge peers from
Alice in Chains to Screaming Trees, vinted.com for the rest of the band list; Poshmark US for every band (and Canada
for the main five); Mercari and Depop for the main five and the first grunge peers.
Dating: Dec 15 00:00 UTC on Vinted is interpolated between the Dec 14 20:50 and Dec 15 11:18 crawls (96.6 ids/s).

Usage: python -m inventory_finder.allapps_dec15_overnight_90s "<when>"
Output: output/allapps_dec15_overnight_90s/index.html + photos/.
"""
import glob
import sys
from collections import Counter
from pathlib import Path

from . import allapps_2days_90s as D
from . import fresh24_90s as N

D.OUT = Path("output/allapps_dec15_overnight_90s")
D.FILES = sorted(glob.glob("data/crawl23/*.txt"))
D.START, D.V_START = 1797281400, 11218405762        # Dec 14 20:50 UTC; newest Vinted id the evening crawl read
D.DAY, D.V_DAY = 1797292800, 11219507170            # Dec 15 00:00 UTC (interpolated on Vinted)
D.NEXT, D.V_NEXT = 10**12, 10**15


def day_tag(t=None, vid=None):
    if vid is not None:
        t = D.START if vid <= D.V_DAY else D.DAY
    return "Listed today (Dec 15)" if t >= D.DAY else "Listed last night (Dec 14, after 20:50 UTC)"


D.day_tag = day_tag
D.SUB = (D.SUB.replace("Each Vinted and Poshmark listing is marked <b>Listed today (Dec 13)</b> or <b>Listed "
                       "yesterday (Dec 12)</b> (UTC)", "Everything here was listed since the last page (Dec 14 20:50 "
                       "UTC); each Vinted and Poshmark listing is marked <b>Listed today (Dec 15)</b> or <b>Listed "
                       "last night (Dec 14)</b>")
         .replace("and the start of Dec 12 is an estimate, so a few listings from late Dec 11 may be counted as Dec "
                  "12", "which is close (within about an hour around midnight)")
         .replace("for the others crawled", "for the grunge peers to Screaming Trees; US for the rest"))
D.COVER = ("Mercari and Depop were read for the main five bands and the first grunge peers; Vinted US and Poshmark "
           "US for every band on the list.")
_main = D.main


def main(when_read):
    d, st = _main(when_read)
    p = D.OUT / "index.html"
    p.write_text(p.read_text().replace("Today and Yesterday, Every App: 90s Only", "Overnight, Every App: 90s Only")
                 .replace("Dec 12 and Dec 13 on every app", "Overnight (Dec 14 20:50 to Dec 15 11:20 UTC) on every app"))
    return d, st


if __name__ == "__main__":
    d, st = main(sys.argv[-1])
    print(st)
    keep = {r["url"]: r for r in d if not r["kind"].startswith(N.DROP)}
    print(len(keep), "kept by app", Counter(r["src"] for r in keep.values()))
    print(Counter(r["kind"] for r in keep.values()).most_common())
    print(Counter(" · ".join(r["where"].split(" · ")[:2]) for r in keep.values()).most_common())

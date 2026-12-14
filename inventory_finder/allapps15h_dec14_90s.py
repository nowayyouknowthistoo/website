"""Last 15 hours (Dec 13 21:10 to Dec 14 12:10 UTC), every app, 90s only. Same apps, bands and rules as
allapps_2days_90s; reads data/crawl21 (Dec 14 12:10-12:25 UTC).

Coverage: Vinted all 9 sites for the five main bands, Germany/Portugal/UK/US/Australia for Alice in Chains and Pearl
Jam, vinted.com for most of the rest; Poshmark US for every band (and Canada for the main five); Mercari and Depop for
the main bands and the biggest others.

Usage: python -m inventory_finder.allapps15h_dec14_90s "<when>"
Output: output/allapps15h_dec14_90s/index.html + photos/.
"""
import glob
import sys
from collections import Counter
from pathlib import Path

from . import allapps_2days_90s as D
from . import fresh24_90s as N

D.OUT = Path("output/allapps15h_dec14_90s")
D.FILES = sorted(glob.glob("data/crawl21/*.txt"))
D.START, D.V_START = 1797196196, 11205586320        # Dec 13 21:10 UTC; Vinted id then (239.5 ids/s fit)
D.DAY, D.V_DAY = 1797206400, 11208030369             # Dec 14 00:00 UTC
D.NEXT, D.V_NEXT = 10**12, 10**15                    # nothing after the window


def day_tag(t=None, vid=None):
    if vid is not None:
        t = D.START if vid <= D.V_DAY else D.DAY
    return "Listed today (Dec 14)" if t >= D.DAY else "Listed last night (Dec 13, after 21:10 UTC)"


D.day_tag = day_tag
D.SUB = (D.SUB.replace("Each Vinted and Poshmark listing is marked <b>Listed today (Dec 13)</b> or <b>Listed "
                       "yesterday (Dec 12)</b> (UTC)", "Everything here was listed in the last 15 hours (since Dec 13 "
                       "21:10 UTC); each Vinted and Poshmark listing is marked <b>Listed today (Dec 14)</b> or <b>Listed "
                       "last night (Dec 13)</b>")
         .replace("and the start of Dec 12 is an estimate, so a few listings from late Dec 11 may be counted as Dec "
                  "12", "which is close (within about an hour)")
         .replace("for the others crawled", "for Alice in Chains and Pearl Jam; US for most of the rest"))
D.COVER = ("To stay inside the free fetch allowance, Vinted was read on the US site only for most of the smaller bands "
           "(plus UK and Germany for a few), and Mercari and Depop for the main bands and the biggest others; Poshmark "
           "was read for every band.")
_main = D.main


def main(when_read):
    import re
    d, st = _main(when_read)
    p = D.OUT / "index.html"
    t = p.read_text().replace("Today and Yesterday, Every App: 90s Only", "Last 15 Hours, Every App: 90s Only") \
        .replace("Dec 12 and Dec 13 on every app", "Last 15 hours on every app")
    p.write_text(t)
    return d, st


if __name__ == "__main__":
    d, st = main(sys.argv[-1])
    print(st)
    keep = {r["url"]: r for r in d if not r["kind"].startswith(N.DROP)}
    print(len(keep), "kept by app", Counter(r["src"] for r in keep.values()))
    print(Counter(" · ".join(r["where"].split(" · ")[:2]) for r in keep.values()).most_common())

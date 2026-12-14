"""Since this morning's page (Dec 14 12:10 UTC to about 20:50 UTC), every app, 90s only. Same apps, bands and rules
as allapps_2days_90s; reads data/crawl22 (Dec 14 20:48-20:52 UTC).

Coverage: Vinted all 9 sites for the five main bands, Germany/Portugal/UK/US/Australia for the grunge peers from
Alice in Chains to Mother Love Bone; Poshmark US (and Canada for the main five); Mercari and Depop for the main
five and the first grunge peers. The rest of the band list wasn't read this time.

Usage: python -m inventory_finder.allapps_dec14_evening_90s "<when>"
Output: output/allapps_dec14_evening_90s/index.html + photos/.
"""
import glob
import sys
from collections import Counter
from pathlib import Path

from . import allapps_2days_90s as D
from . import fresh24_90s as N

D.OUT = Path("output/allapps_dec14_evening_90s")
D.FILES = sorted(glob.glob("data/crawl22/*.txt"))
D.START, D.V_START = 1797250200, 11212070160        # Dec 14 12:10 UTC; newest Vinted id the morning crawl read
D.DAY, D.V_DAY = 1797250200, 11212070160
D.NEXT, D.V_NEXT = 10**12, 10**15


def day_tag(t=None, vid=None):
    return "Listed today since 12:10 UTC (Dec 14)"


D.day_tag = day_tag
D.SUB = (D.SUB.replace("Each Vinted and Poshmark listing is marked <b>Listed today (Dec 13)</b> or <b>Listed "
                       "yesterday (Dec 12)</b> (UTC)", "Everything here was listed since this morning's page (Dec 14 "
                       "12:10 UTC)")
         .replace("and the start of Dec 12 is an estimate, so a few listings from late Dec 11 may be counted as Dec "
                  "12", "which is close (within a few minutes)")
         .replace("for the others crawled", "for the grunge peers from Alice in Chains to Mother Love Bone"))
D.COVER = ("This catch-up covers the five main bands on every app and the first grunge peers (Alice in Chains, Pearl "
           "Jam, Mudhoney, Stone Temple Pilots, Screaming Trees, Mother Love Bone); the rest of the band list wasn't "
           "read this time.")
_main = D.main


def main(when_read):
    d, st = _main(when_read)
    p = D.OUT / "index.html"
    p.write_text(p.read_text().replace("Today and Yesterday, Every App: 90s Only", "Since This Morning, Every App: 90s Only")
                 .replace("Dec 12 and Dec 13 on every app", "Since this morning (Dec 14 12:10 UTC) on every app"))
    return d, st


if __name__ == "__main__":
    d, st = main(sys.argv[-1])
    print(st)
    keep = {r["url"]: r for r in d if not r["kind"].startswith(N.DROP)}
    print(len(keep), "kept by app", Counter(r["src"] for r in keep.values()))
    print(Counter(r["kind"] for r in keep.values()).most_common())
    print(Counter(" · ".join(r["where"].split(" · ")[:2]) for r in keep.values()).most_common())

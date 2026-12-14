"""Today and yesterday (Dec 12 and Dec 13 2026 UTC), every app, 90s only: Vinted, Depop, Poshmark (US and Canada)
and Mercari for the same bands as allapps_90s. Reads data/crawl20 (Dec 14 00:05-00:35 UTC) and data/crawl19 (Dec 13
13:27-14:20 UTC) for the Poshmark, Mercari and Depop results it read then.

Dating:
  Vinted: item number against ids interpolated from known (id, time) points. DAY (Dec 13 00:00 UTC) lies between
    the crawl17 and crawl18 points, so it is close; START (Dec 12 00:00 UTC) is before every known point and is
    extrapolated at ~170 ids/s, so the oldest few hours of Dec 12 are approximate.
  Poshmark: a listing id starts with its creation time (hex Unix seconds), so it is dated exactly.
  Depop and Mercari show no dates: their newest results that no earlier page showed are included and marked.

Every dated listing is marked "Listed today (Dec 13)" or "Listed yesterday (Dec 12)" (or "Just listed (Dec 14)"
for the few posted after midnight UTC while the crawl ran), plus whether an earlier page already showed it.

Usage: python -m inventory_finder.allapps_2days_90s "<when>"
Output: output/allapps_2days_90s/index.html + photos/.
"""
import glob
import json
import re
import sys
from collections import Counter
from pathlib import Path

from . import allapps_90s as P
from . import alltime_90s as T
from . import bands_all_page as A
from . import fresh24_90s as N
from . import full_hunt as F

OUT = Path("output/allapps_2days_90s")
FILES = sorted(glob.glob("data/crawl20/*.txt")) + sorted(glob.glob("data/crawl19/*.txt"))
START, DAY, NEXT = 1797033600, 1797120000, 1797206400       # Dec 12, Dec 13, Dec 14 00:00 UTC
V_START = 11178988515      # Vinted id at Dec 12 00:00 (extrapolated, approximate)
V_DAY = 11192995308        # Vinted id at Dec 13 00:00 (between the crawl17 and crawl18 points)
V_NEXT = 11208030369       # Vinted id at Dec 14 00:00 (just before the newest ids this crawl saw)


def day_tag(t=None, vid=None):
    if vid is not None:
        t = START if vid <= V_DAY else DAY if vid <= V_NEXT else NEXT
    return ("Just listed (Dec 14, after midnight UTC)" if t >= NEXT else
            "Listed today (Dec 13)" if t >= DAY else "Listed yesterday (Dec 12)")


def when(r, old):
    u = r["url"]
    if r["src"] in ("Mercari", "Poshmark US", "Poshmark Canada") and P.NOT_CLOTHES.search(r["title"]) and not \
            re.search(r"\b(t-?shirt|tee|shirt|hoodie|sweatshirt|crewneck|long ?sleeve)\b", r["title"], re.I):
        return False
    if r["src"] == "Vinted":
        lid = A.listing_id(u)
        if int(lid) <= V_START:
            return False
        tag = day_tag(vid=int(lid))
    elif r["src"].startswith("Poshmark"):
        m = P.POSH_ID.search(u)
        if not m or int(m.group(1)[:8], 16) < START:
            return False
        lid = m.group(1)
        tag = day_tag(t=int(m.group(1)[:8], 16))
    else:
        m = P.MERC_ID.search(u) if r["src"] == "Mercari" else None
        lid = m.group(1) if m else A.listing_id(u)
        if lid in old:
            return False
        r["where"] = f"Newest on {r['src']}, not on any earlier page ({r['src']} shows no date) · " + r["where"]
        return True
    r["where"] = ("already on an earlier page · " if lid in old else "NOT SEEN BEFORE · ") + tag + " · " + r["where"]
    return True


SUB = ("Every app the fetcher can read, newest first, read __WHEN__: Vinted (all 9 country sites for the five main "
       "bands; Germany, Portugal, UK, US and Australia for the others crawled), Poshmark US (and Canada for the five "
       "main bands), Mercari US and Depop US. Each Vinted and Poshmark listing is marked <b>Listed today (Dec 13)</b> "
       "or <b>Listed yesterday (Dec 12)</b> (UTC), and <b>NOT SEEN BEFORE</b> or <b>already on an earlier page</b>. "
       "Poshmark dates are exact (from the listing id); Vinted dates come from the item number, and the start of "
       "Dec 12 is an estimate, so a few listings from late Dec 11 may be counted as Dec 12. Depop and Mercari show "
       "no dates, so their newest results that no earlier page showed are included and marked. __COVER__ eBay and "
       "Etsy block the fetcher, so they aren't here. <b>Kept:</b> title or tag brand shows a 90s sign. <b>Moved to "
       "the Dropped tabs</b> (not in All): __DROPS__. The tag check reads the title and brand only (it can't see the "
       "tag photo), so check the neck tag before buying. The line under each listing gives the garment and the 90s "
       "sign: <b style=\"color:var(--strong)\">strong</b> or <b style=\"color:var(--maybe)\">possible</b>. Prices "
       "are the seller's price in USD before fees. Tap a photo to open the listing.")
COVER = ("The free fetch allowance ran out before Vinted was read for the bands from Dinosaur Jr. on down the list, "
         "and before the deepest Nirvana pages (pages 3+ timed out), so those are only partly covered here; Poshmark, "
         "Mercari and Depop were read for every band.")


def main(when_read):
    T.setup()
    N.ALL_TIME, N.FILES, N.OUT = False, FILES, OUT
    N.SOURCES = (A.vinted, A.poshmark, A.depop, P.mercari)
    P.FILES, P.OUT = FILES, OUT
    old = P.shown_before()
    N.WHEN = lambda r, _: when(r, old)
    stats = Counter()
    d = N.rows(stats)
    drops = (f"{stats['printed tag / modern blank / reprint']:,} with a printed tag, tagless or modern blank, reprint or "
             f"2000s date; {stats['modern']:,} modern by brand or title; {stats['no 90s sign']:,} with no 90s sign in "
             f"the title or tag; {stats['not band merch']:,} not band merch, of {stats['new for these bands']:,} "
             f"listings for these bands")
    F.main(d, OUT, "Today and Yesterday, Every App: 90s Only", "Dec 12 and Dec 13 on every app, 90s only: Nirvana, "
           "Chili Peppers, Soundgarden, Smashing Pumpkins and the rest", SUB.replace("__WHEN__", when_read)
           .replace("__DROPS__", drops).replace("__COVER__", COVER), prefix="y")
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
    keep = [r for r in d if not r["kind"].startswith(N.DROP)]
    print(Counter(r["kind"] for r in d).most_common())
    print("kept by app", Counter(r["src"] for r in {r["url"]: r for r in keep}.values()))
    print(Counter(" · ".join(r["where"].split(" · ")[:2]) for r in keep).most_common())

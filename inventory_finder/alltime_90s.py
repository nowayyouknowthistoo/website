"""All time, 90s only: Nirvana / Kurt Cobain, Red Hot Chili Peppers, Soundgarden, Smashing Pumpkins, the rest of the
band list, and bands picked to go with it, from every Vinted and Depop page saved so far (data/crawl2 to data/crawl16,
data/vinted, data/depop; never data/og_lists).

Same rules as fresh24_90s.rows() with no date cut and nothing hidden for having been shown before: listings whose
title or tag brand shows a 90s sign are kept; printed-tag / tagless / modern-blank / reprint / 2000s, modern,
no-90s-sign and not-band-merch listings go to the Dropped tabs (kept out of All).

Usage: python -m inventory_finder.alltime_90s "<when>"
Output: output/alltime_90s/index.html + photos/.
"""
import glob
import json
import re
import sys
from collections import Counter
from pathlib import Path

from . import fresh24_90s as N
from . import full_hunt as F
from . import lips_hunt as L

OUT = Path("output/alltime_90s")
CAP = 2000
FILES = sorted({f for d in range(2, 17) for f in glob.glob(f"data/crawl{d}/*.txt")} |
               set(glob.glob("data/vinted/**/*.json", recursive=True)) |
               set(glob.glob("data/vinted/**/*.txt", recursive=True)) |
               set(glob.glob("data/depop/*.json")) | set(glob.glob("data/depop/*.txt")))
assert not any("og_lists" in f for f in FILES)

# picked to go with the list: Kurt's favourites and the 90s alt / punk / indie scene around it
SUGGESTED = [
    ("Daniel Johnston", r"daniel johnston|hi,? how are you"),
    ("The Vaselines", r"vaselines"),
    ("The Jesus Lizard", r"jesus lizard"),
    ("Flipper", r"\bflipper\b(?=.*\b(band|punk|generic|sex bomb|hardcore|tour|8\d|9\d|19\d\d)\b)|generic flipper"),
    ("Wipers", r"\bwipers\b(?=.*\b(band|punk|youth of america|over the edge|greg sage|tour)\b)|greg sage"),
    ("Shonen Knife", r"shonen knife"),
    ("Beastie Boys", r"beastie ?boys|grand royal|ill communication|paul'?s boutique"),
    ("Beck", r"\bbeck\b(?=.*\b(odelay|mellow gold|loser|tour|band|concert|midnite vultures|9\d|199\d)\b)"),
    ("Weezer", r"weezer|pinkerton"),
    ("Fugazi", r"fugazi|dischord"),
    ("Bad Brains", r"bad brains"),
    ("White Zombie", r"white zombie|rob zombie"),
    ("Teenage Fanclub", r"teenage fanclub|bandwagonesque"),
    ("Hüsker Dü", r"h[uü]sker ?d[uü]|bob mould"),
    ("The Replacements", r"\breplacements\b(?=.*\b(band|tour|westerberg|tim|pleased to meet|let it be|8\d|9\d|19\d\d)\b)"),
    ("Jawbreaker", r"jawbreaker(?=.*\b(band|tour|24 hour|dear you|bivouac|unfun|punk|9\d|199\d)\b)"),
    ("Minutemen", r"minutemen|d\.? ?boon|mike watt"),
]


def setup():
    have = {n for n, _ in N.MAIN} | {n for n, _ in N.OTHER} | {"Alice In Chains"}
    extra = [(n, p) for n, p in F.BAND_RE if n not in have]
    have |= {n for n, _ in extra}
    extra += [(n, re.compile(p, re.I)) for n, p in L.BANDS if n not in have and n != "Animal Collective"]
    have |= {n for n, _ in extra}
    extra += [(n, re.compile(p, re.I)) for n, p in SUGGESTED if n not in have]
    N.EXTRA, N.FILES, N.OUT, N.ALL_TIME = extra, FILES, OUT, True
    return extra


SUB = ("Every listing saved from Vinted (all country sites) and Depop US in this project's searches, no time limit, "
       "read __WHEN__. Older ones may have sold since, so open the listing to check. Tabs: Nirvana / Kurt Cobain, "
       "Red Hot Chili Peppers, Soundgarden, Smashing Pumpkins, the rest of your band list, Flaming Lips and the "
       "bands around them, and bands added for you (Daniel Johnston, The Vaselines, Jesus Lizard, Flipper, Wipers, "
       "Shonen Knife, Beastie Boys, Beck, Weezer, Fugazi, Bad Brains, White Zombie, Teenage Fanclub, Hüsker Dü, The "
       "Replacements, Jawbreaker, Minutemen). The 90s grunge and alt peers (Pearl Jam, Alice in Chains, Mudhoney, "
       "Hole, L7, Melvins, Sonic Youth, Tool, Jane's Addiction and more) share the Other 90s bands tab. <b>Kept:</b> "
       "listings whose title or tag brand shows a 90s sign. <b>Moved to the Dropped tabs</b> (not in All): "
       "__DROPS__. The tag check reads the title and brand only (it can't see the tag photo), so check the neck tag "
       "before buying. The line under each listing gives the garment and the 90s sign: "
       "<b style=\"color:var(--strong)\">strong</b> or <b style=\"color:var(--maybe)\">possible</b>. Prices are the "
       "seller's price in USD before fees, as last seen. Tap a photo to open the listing.")


def main(when):
    setup()
    stats = Counter()
    d = N.rows(stats)
    # a page holds about 20,000 photos at most: each Dropped tab shows its CAP priciest listings
    per = Counter()
    keep = []
    for r in d:
        if r["kind"].startswith(N.DROP):
            per[r["kind"]] += 1
            if per[r["kind"]] > CAP:
                continue
        keep.append(r)
    d = keep
    for r in d:
        r["where"] = re.sub(r"^(NEW in the last 24h|Newest on Depop[^·]*)· ", "", r["where"])
    drops = (f"{stats['printed tag / modern blank / reprint']:,} with a printed tag, tagless or modern blank, reprint or "
             f"2000s date; {stats['modern']:,} modern by brand or title; {stats['no 90s sign']:,} with no 90s sign in "
             f"the title or tag; {stats['not band merch']:,} not band merch, of {stats['new for these bands']:,} "
             f"listings for these bands. Each Dropped tab shows its {CAP:,} highest-priced listings")
    F.main(d, OUT, "All Time: 90s Only", "All time, 90s only: Nirvana, Chili Peppers, Soundgarden, Smashing Pumpkins "
           "and bands you may like", SUB.replace("__WHEN__", when).replace("__DROPS__", drops), prefix="a")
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
    if "--dry" in sys.argv:
        setup()
        st = Counter()
        d = N.rows(st)
    else:
        d, st = main(sys.argv[-1])
    print(st)
    print(len(d), len({r["url"] for r in d}), Counter(r["src"] for r in d))
    print(Counter(r["kind"] for r in d).most_common())

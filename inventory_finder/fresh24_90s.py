"""Last 24 hours, 90s only: Nirvana / Kurt Cobain, Red Hot Chili Peppers, Soundgarden, Smashing Pumpkins and their
90s peers, from every Vinted country site and Depop US, each searched newest first (data/crawl14).

Unlike fresh24.py, this page keeps ONLY listings whose title or tag brand shows a 90s sign (the "strong" and
"possible" levels of vinted_bands.era), and leaves out:
  * anything era() calls modern (modern tag brands, 2000s+ dates, reprints, modern tours), and listings with no 90s
    sign at all (they are counted in the page subtitle, not shown);
  * printed-tag / tagless shirts: titles that say tagless (unless the tag was cut or removed), printed or
    screen-printed tag/label, and blanks that only come with printed labels (Gildan, Next Level, Bella+Canvas,
    Comfort Colors, Port & Company, District, Hanes tagless, Delta, Alstyle).
The neck tag itself is only checked from the title and brand: a listing photo of a printed tag can't be read here.

24 hours: Vinted by item number against an id interpolated from the Dec 11 crawl (data/crawl14/cutoff.json);
Depop shows no dates, so its newest results not on any earlier page are kept and marked.

Usage: python -m inventory_finder.fresh24_90s [--dry]
Output: output/fresh24_90s/index.html + photos/.
"""
import glob
import json
import re
import sys
from collections import Counter
from pathlib import Path

from . import bands_all_page as A
from . import full_hunt as F
from . import fresh24 as R
from . import grunge_peers_hunt as G
from .bands90s_hunt import NOT_TOP

OUT = Path("output/fresh24_90s")
FILES = glob.glob("data/crawl14/*.txt")
CUT = Path("data/crawl14/cutoff.json")
LS = "Long sleeves (all bands)"
PEERS = "Other 90s bands"
DROP = "Dropped: "
MAIN = [("Nirvana", r"nirvana|in utero|nevermind|bleach\b.*sub ?pop"), ("Kurt Cobain", r"cobain|kobain"),
        ("Red Hot Chili Peppers", r"red ?hot ?chil+i|\brhcp\b|chili peppers|blood ?sugar ?sex|kiedis"),
        ("Soundgarden", r"sound ?garden|chris cornell|badmotorfinger|superunknown"),
        ("Smashing Pumpkins", r"smashing ?pumpkins|billy corgan|siamese dream|mellon collie|\bgish\b")]
MAIN_RE = [(n, re.compile(p, re.I)) for n, p in MAIN]
OTHER = [(n, re.compile(p, re.I)) for n, p in R.GRUNGE + R.TABS[2:] + [b for b in G.BANDS if b[0] not in
         {n for n, _ in R.GRUNGE + R.TABS}]] + [("Jane's Addiction", re.compile(r"jane'?s addiction|perry farrell|ritual de lo", re.I))]
PRINTED = re.compile(r"(?<!cut )(?<!removed )\btag ?less\b(?! ?\(?cut| ?\(?removed)|print(ed)? (neck )?(tag|label)|"
                     r"screen ?print(ed)? (neck )?(tag|label)|(tag|label) (is )?(screen ?)?printed|heat ?(press|transfer)|"
                     r"hanes tag ?less|reprint|repro\b|re-?issue|90s style|vintage style|retro style|"
                     r"\b(20[0-2]\d)\b(?! ?-? ?(19|9)\d)|"
                     # albums and tours from 2000 on
                     r"10,? ?000 days|fear inoculum|lateralus|stadium arcadium|\bby the way\b|i'?m with you|unlimited love|"
                     r"dream canteen|\bgetaway\b|king animal|lightning bolt|gigaton|backspacer|riot act|monuments to an elegy|"
                     r"shiny and oh so bright|\batum\b|\bcyr\b|zeitgeist|oceania", re.I)
# "Kurt Cobain style" knitwear, cardigans and glasses (not band merch), unless the title also says Nirvana
STYLE = re.compile(r"sweater|sweter|sweat ?er|knit|cardigan|pull\b|jumper|mohair|flannel|glasses|sunglasses|strick|"
                   r"pullover|grandpa|jacket|jacke", re.I)
NOT_BAND = re.compile(r"breeders'? ?cup|churchill downs|race for the cure|cure for (the|a|cancer)\b", re.I)
PRINTED_BRAND = re.compile(r"gildan|next ?level|bella|canvas|comfort colou?rs|port ?(&|and) ?company|^district|"
                           r"\bdelta\b|alstyle|rock ?off|amplified|bravado|merch ?traffic|h ?& ?m|primark|zara|pull ?&|"
                           r"bershka|shein|uniqlo|divided|cotton ?on|new yorker|sinsay|reserved|c ?& ?a\b|stradivarius|"
                           r"tally|topshop|asos|boohoo|forever ?21|urban outfitters|hot topic|terranova|kiabi|pepco|"
                           r"fb sister|cropp|house|mango|levi", re.I)


def crawl_time():
    return json.loads(CUT.read_text())["newest"][1]


def bands_of(title, brand):
    text = f"{title} {brand}"
    main = [n for n, p in MAIN_RE if p.search(text)]
    if "Kurt Cobain" in main and "Nirvana" not in main:
        main.append("Nirvana")
    main += [n for n, p in EXTRA if p.search(title) and not (n == "Metallica" and F.NOT_METALLICA.search(title))]
    other = [n for n, p in OTHER if p.search(title)]
    return main, other


TAG = "NEW in the last 24h"   # today_90s: "Listed today"
MARK_SEEN = False   # today_90s: say on each Vinted listing whether an earlier page already showed it
ALL_TIME = False   # alltime_90s: no date cut, nothing skipped for having been shown before
SKIP_SEEN = False   # rerun(): also leave out Vinted listings already on an earlier page
EXTRA = []   # more bands with their own tabs (rerun() fills this from full_hunt.BANDS)
SOURCES = None   # listing generators to read (default: Vinted and Depop); allapps_90s adds Poshmark and Mercari
WHEN = None   # allapps_90s: fn(row, earlier-page ids) -> keep?, replacing the Vinted id / Depop seen-before rules


def rows(stats=None):
    stats = stats if stats is not None else Counter()
    cut = 0 if ALL_TIME or WHEN else json.loads(CUT.read_text())["id"]
    old = set() if ALL_TIME or WHEN else A.shown_before(skip=OUT)
    out, seen = [], set()
    for gen in SOURCES or (A.vinted, A.depop):
        for r in gen(FILES):
            alt = r.pop("alt", "")
            text = f"{r['title']} {alt}"
            if r["url"] in seen or r["usd"] > 50000 or A.junk(text, r["brand"]) or NOT_TOP.search(text):
                continue
            seen.add(r["url"])
            lid = A.listing_id(r["url"])
            if WHEN:
                if not WHEN(r, old):
                    continue
            elif ALL_TIME:
                pass
            elif r["src"] == "Vinted":
                if int(lid) <= cut or (SKIP_SEEN and lid in old):
                    continue
                r["where"] = TAG + " · " + r["where"]
                if MARK_SEEN and lid in old:
                    r["where"] = "already on an earlier page · " + r["where"]
                elif MARK_SEEN:
                    r["where"] = "NOT SEEN BEFORE · " + r["where"]
            else:
                if lid in old:
                    continue
                r["where"] = "Newest on Depop, not on any earlier page (Depop shows no date) · " + r["where"]
            main, other = bands_of(r["title"], r["brand"])
            if not main and not other:
                continue
            if main == ["Grateful Dead (under $60)"] and r["usd"] > 60:
                continue
            stats["new for these bands"] += 1
            level, notes = A.notes_for(r["title"], r["brand"])
            why = None
            if (STYLE.search(r["title"]) and not re.search(r"nirvana|tour|band|concert", r["title"], re.I) and
                    not any(n in main for n in ("Red Hot Chili Peppers", "Soundgarden", "Smashing Pumpkins"))) \
                    or NOT_BAND.search(text):
                why = "not band merch"
            elif PRINTED.search(text) or PRINTED_BRAND.search(r["brand"] or ""):
                m = PRINTED.search(text) or PRINTED_BRAND.search(r["brand"] or "")
                why, notes = "printed tag / modern blank / reprint", notes + [f"dropped for: {m.group(0)}"]
            elif level == "modern":
                why = "modern"
            elif level not in ("strong", "possible"):
                why = "no 90s sign"
            if why:
                stats[why] += 1
                out.append({**r, "kind": f"{DROP}{why}", "level": level,
                            "notes": notes + [" / ".join(main + other)]})
                continue
            stats["kept"] += 1
            if F.LONG.search(text) and "long sleeve" not in notes:
                notes[0] = "long sleeve"
            if other:
                notes = notes + [" / ".join(other)]
            for band in main + ([PEERS] if other else []):
                out.append({**r, "kind": band, "level": level, "notes": notes})
            if notes[0] == "long sleeve":
                out.append({**r, "kind": LS, "level": level, "notes": notes + [" / ".join(main + other)]})
    out.sort(key=lambda r: (r["kind"].startswith(DROP), r["level"] != "strong", -r["usd"]))
    return out


SUB = ("Only 90s pieces listed in the last 24 hours (read __WHEN__) for Nirvana / Kurt Cobain, Red Hot Chili Peppers, "
       "Soundgarden, Smashing Pumpkins and the 90s bands around them (Pearl Jam, Alice in Chains, Mudhoney, Stone "
       "Temple Pilots, Screaming Trees, Mother Love Bone, Temple of the Dog, Hole, L7, Babes in Toyland, Mad Season, "
       "Silverchair, Melvins, Sonic Youth, Sub Pop, Faith No More, Primus, Bush, Candlebox, Veruca Salt, The Breeders, "
       "Toadies, Tool, Afghan Whigs, Green River, Local H, Urge Overkill, Jane's Addiction). Sources: Vinted on all of "
       "its country sites and Depop US, each searched newest first. <b>Kept:</b> listings whose title or tag brand shows "
       "a 90s sign. <b>Moved to the Dropped tabs</b> (not in All): __DROPS__. The tag check reads the title and brand only (it can't see the tag "
       "photo), so check the neck tag before buying. Vinted listings are dated by item number; Depop shows no dates, so "
       "its newest results that weren't on any earlier page are included and marked. The line under each listing gives "
       "the garment and the 90s sign: <b style=\"color:var(--strong)\">strong</b> or "
       "<b style=\"color:var(--maybe)\">possible</b>. Prices are the seller's price in USD before fees. Tap a photo to "
       "open the listing.")


def main(when):
    stats = Counter()
    d = rows(stats)
    drops = (f"{stats['printed tag / modern blank / reprint']:,} with a printed tag, tagless or modern blank, reprint or "
             f"2000s date; {stats['modern']:,} modern by brand or title; {stats['no 90s sign']:,} with no 90s sign in "
             f"the title or tag; {stats['not band merch']:,} not band merch (Kurt Cobain style knitwear and the like), of "
             f"{stats['new for these bands']:,} new listings for these bands")
    F.main(d, OUT, "Last 24 Hours: 90s Only", "Last 24 hours, 90s only: Nirvana, Chili Peppers, Soundgarden, Smashing "
           "Pumpkins and 90s peers", SUB.replace("__WHEN__", when).replace("__DROPS__", drops), prefix="n")
    # "All" lists the kept listings only, and the Dropped tabs go last
    page = (OUT / "index.html").read_text()
    m = re.search(r",KINDS=(\[[^\]]*\]),DATA=", page)
    kinds = json.loads(m.group(1))
    page = page.replace("FIRST=DATA.map(r=>!SEEN.has(r.url)", 'FIRST=DATA.map(r=>!r.kind.startsWith("Dropped")&&!SEEN.has(r.url)', 1)
    new = [k for k in kinds if not k.startswith(DROP)] + sorted(k for k in kinds if k.startswith(DROP))
    page = page[:m.start(1)] + json.dumps(new) + page[m.end(1):]
    (OUT / "index.html").write_text(page)
    return d, stats


RERUN_SUB = ("Vinted only, every country site, newest first, read __WHEN__: only listings that weren't on any page "
             "you've already seen. Nirvana / Kurt Cobain, Red Hot Chili Peppers, Soundgarden and Smashing Pumpkins: "
             "what came in since the last run. The rest of your band list (Metallica, Nine Inch Nails, Foo Fighters, "
             "Pixies, The Cure, Rage Against the Machine, Radiohead, Marilyn Manson, The Offspring, Dead Kennedys, "
             "Grateful Dead under $60, Dinosaur Jr, Meat Puppets, Lollapalooza, The Smiths / Morrissey, Helmet, Lush, "
             "The Sundays, Cocteau Twins, Freaknik, Mosquitohead): the last 24 hours; Metallica's big sites are "
             "covered for about the newest 400 listings each. <b>Kept:</b> listings whose title or tag brand shows a "
             "90s sign. <b>Moved to the Dropped tabs</b> (not in All): __DROPS__. The tag check reads the title and "
             "brand only (it can't see the tag photo), so check the neck tag before buying. The line under each "
             "listing gives the garment and the 90s sign: <b style=\"color:var(--strong)\">strong</b> or "
             "<b style=\"color:var(--maybe)\">possible</b>. Prices are the seller's price in USD before fees. Tap a "
             "photo to open the listing.")


def rerun(when):
    """Dec 12 rerun: Vinted only (data/crawl15), main bands since crawl14 plus the rest of full_hunt's band list."""
    global FILES, CUT, OUT, EXTRA, SUB, SKIP_SEEN
    SKIP_SEEN = True
    FILES, CUT, OUT = glob.glob("data/crawl15/*.txt"), Path("data/crawl15/cutoff.json"), Path("output/fresh_rerun")
    have = {n for n, _ in MAIN} | {n for n, _ in OTHER} | {"Alice In Chains"}
    EXTRA = [(n, p) for n, p in F.BAND_RE if n not in have]
    SUB = RERUN_SUB
    stats = Counter()
    d = rows(stats)
    drops = (f"{stats['printed tag / modern blank / reprint']:,} with a printed tag, tagless or modern blank, reprint or "
             f"2000s date; {stats['modern']:,} modern by brand or title; {stats['no 90s sign']:,} with no 90s sign in "
             f"the title or tag; {stats['not band merch']:,} not band merch, of {stats['new for these bands']:,} new "
             f"listings for these bands")
    F.main(d, OUT, "Vinted: New Since Last Run", "Vinted, new since last run: 90s only, your bands", 
           SUB.replace("__WHEN__", when).replace("__DROPS__", drops), prefix="r")
    page = (OUT / "index.html").read_text()
    m = re.search(r",KINDS=(\[[^\]]*\]),DATA=", page)
    kinds = json.loads(m.group(1))
    page = page.replace("FIRST=DATA.map(r=>!SEEN.has(r.url)", 'FIRST=DATA.map(r=>!r.kind.startsWith("Dropped")&&!SEEN.has(r.url)', 1)
    new = [k for k in kinds if not k.startswith(DROP)] + sorted(k for k in kinds if k.startswith(DROP))
    page = page[:m.start(1)] + json.dumps(new) + page[m.end(1):]
    (OUT / "index.html").write_text(page)
    return d, stats


if __name__ == "__main__":
    if "--rerun" in sys.argv:
        d, st = rerun(sys.argv[-1])
        print(st, Counter(r["kind"] for r in d).most_common())
        sys.exit()
    st = Counter()
    d = rows(st) if "--dry" in sys.argv else main(sys.argv[-1])[0]
    print(st)
    print(len(d), len({r["url"] for r in d}), Counter(r["level"] for r in d), Counter(r["src"] for r in d))
    print(Counter(r["kind"] for r in d).most_common())

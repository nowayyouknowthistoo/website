"""The Flaming Lips and bands like them, every price: Vinted (all 9 site groups), Depop US and Poshmark US (data/crawl11).

Bands: Flaming Lips, Mercury Rev, Butthole Surfers, Neutral Milk Hotel, Spiritualized, Spacemen 3, Grandaddy,
Built to Spill, Modest Mouse, Pavement, Sebadoh, Olivia Tremor Control, Apples in Stereo, Animal Collective,
Mazzy Star, Dinosaur Jr.

Usage: python -m inventory_finder.lips_hunt [--dry]
Output: output/lips_hunt/index.html + photos/.
"""
import glob
import re
from collections import Counter
from pathlib import Path

from . import bands_all_page as A
from . import full_hunt as F
from .bands90s_hunt import NOT_TOP

OUT = Path("output/lips_hunt")
FILES = glob.glob("data/crawl11/*.txt")
LS = "Long sleeves (all bands)"

BANDS = [
    ("The Flaming Lips", r"flaming ?lips|wayne coyne|yoshimi|soft bulletin"),
    ("Mercury Rev", r"mercury rev\b|deserter'?s songs"),
    ("Butthole Surfers", r"butthole ?surfers|gibby haynes"),
    ("Neutral Milk Hotel", r"neutral milk|aeroplane over the sea|jeff mangum"),
    ("Spiritualized", r"spiritualized|ladies and gentlemen we are floating"),
    ("Spacemen 3", r"spacemen ?(3|three)|sonic boom"),
    ("Grandaddy", r"grandaddy"),
    ("Built to Spill", r"built to spill|doug martsch"),
    ("Modest Mouse", r"modest mouse|isaac brock"),
    ("Pavement", r"\bpavement\b(?=.*\b(band|tour|malkmus|slanted|enchanted|crooked rain|wowee|brighten|terror twilight|"
                 r"indie|matador|9\d|199\d|concert|rock)\b)|malkmus"),
    ("Sebadoh", r"sebadoh|lou barlow"),
    ("Olivia Tremor Control", r"olivia tremor"),
    ("The Apples in Stereo", r"apples in stereo"),
    ("Animal Collective", r"animal collective|merriweather"),
    ("Mazzy Star", r"mazzy star|hope sandoval"),
    ("Dinosaur Jr", r"dinosaur ?jr|j\.? ?mascis"),
]
BAND_RE = [(n, re.compile(p, re.I)) for n, p in BANDS]


def bands_of(title, brand=""):
    text = f"{title} {brand}"
    return [n for n, p in BAND_RE if p.search(text)]


def rows():
    out, seen = [], set()
    for gen in (A.vinted, A.depop, A.poshmark):
        for r in gen(FILES):
            alt = r.pop("alt", "")
            text = f"{r['title']} {alt}"
            if r["url"] in seen or r["usd"] > 50000 or A.junk(text, r["brand"]) or NOT_TOP.search(text):
                continue
            seen.add(r["url"])
            bands = bands_of(r["title"], r["brand"])
            if not bands:
                continue
            level, notes = A.notes_for(r["title"], r["brand"])
            if F.LONG.search(text) and "long sleeve" not in notes:
                notes[0] = "long sleeve"
            if re.search(r"concert|tour|lollapalooza|festival", r["title"], re.I):
                notes.append("tour / concert")
            for band in bands:
                out.append({**r, "kind": band, "level": level, "notes": notes})
            if notes[0] == "long sleeve":
                out.append({**r, "kind": LS, "level": level, "notes": notes + [" / ".join(bands)]})
    out.sort(key=lambda r: -r["usd"])
    return out


SUB = ("Every price, every listing for the Flaming Lips and bands in the same orbit: Mercury Rev, Butthole Surfers, "
       "Neutral Milk Hotel, Spiritualized, Spacemen 3, Grandaddy, Built to Spill, Modest Mouse, Pavement, Sebadoh, "
       "Olivia Tremor Control, the Apples in Stereo, Animal Collective, Mazzy Star and Dinosaur Jr. Read Dec 11, 2026 "
       "from Vinted on all of its country sites (priciest first, page after page until the results stopped naming "
       "the band), Depop US (each band, and band + \"vintage\", across four price ranges) and Poshmark US (priciest "
       "first). eBay blocks the reader, so it isn't included. Nothing is left out for looking modern; you decide. "
       "The line under each listing gives the garment and any 90s sign: <b style=\"color:var(--strong)\">strong</b>, "
       "<b style=\"color:var(--maybe)\">possible</b>, or <i>looks modern</i>. Pick <b>90s signs</b> in the era menu "
       "for the likely originals. Prices are the seller's price in USD before fees. Tap a photo to open the listing.")


def main():
    return F.main(rows(), OUT, "Flaming Lips and Friends", "The Flaming Lips + similar bands: Vinted every country, "
                  "Depop, Poshmark", SUB, prefix="l")


if __name__ == "__main__":
    import sys
    d = rows() if "--dry" in sys.argv else main()
    u = {r["url"]: r for r in d}.values()
    print(len(d), len(u), Counter(r["level"] for r in u), Counter(r["src"] for r in u))
    print(Counter(r["kind"] for r in d).most_common())

"""Nirvana, Kurt Cobain, Red Hot Chili Peppers, Smashing Pumpkins and Soundgarden, every price: Vinted (all 9 site
groups), Depop US and Poshmark US (data/crawl13).

Usage: python -m inventory_finder.big5_hunt [--dry]
Output: output/big5_hunt/index.html + photos/."""
import glob
import re
from collections import Counter
from pathlib import Path

from . import bands_all_page as A
from . import full_hunt as F
from .bands90s_hunt import NOT_TOP

OUT = Path("output/big5_hunt")
FILES = glob.glob("data/crawl13/*.txt")
LS = "Long sleeves (all bands)"

BANDS = [
    ("Nirvana", r"nirvana|kurt cobain|in utero|nevermind"),
    ("Kurt Cobain", r"cobain"),
    ("Red Hot Chili Peppers", r"red hot chil+i|chil+i peppers|\brhcp\b|kiedis|blood ?sugar ?sex"),
    ("Smashing Pumpkins", r"smashing pumpkins|billy corgan|siamese dream|mellon collie|\bgish\b"),
    ("Soundgarden", r"soundgarden|chris cornell|superunknown|badmotorfinger"),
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


SUB = ("Every price, every listing for Nirvana (and Kurt Cobain), the Red Hot Chili Peppers, the Smashing Pumpkins and "
       "Soundgarden. "
       "Read Dec 11, 2026 from Vinted on all of its country sites (priciest first, page after page until the results "
       "stopped naming the band), Depop US (each band, and band + \"vintage\", across four price ranges) and Poshmark US "
       "(priciest first). eBay blocks the reader, so it isn't included. Nothing is left out for looking modern; you decide. "
       "The line under each listing gives the garment and any 90s sign: <b style=\"color:var(--strong)\">strong</b>, "
       "<b style=\"color:var(--maybe)\">possible</b>, or <i>looks modern</i>. Pick <b>90s signs</b> in the era menu "
       "for the likely originals. Prices are the seller's price in USD before fees. Tap a photo to open the listing.")


def main():
    return F.main(rows(), OUT, "Nirvana, RHCP, Pumpkins, Soundgarden", "Nirvana / Cobain / RHCP / Smashing Pumpkins / Soundgarden: Vinted every country, "
                  "Depop, Poshmark", SUB, prefix="b5")


if __name__ == "__main__":
    import sys
    d = rows() if "--dry" in sys.argv else main()
    u = {r["url"]: r for r in d}.values()
    print(len(d), len(u), Counter(r["level"] for r in u), Counter(r["src"] for r in u))
    print(Counter(r["kind"] for r in d).most_common())

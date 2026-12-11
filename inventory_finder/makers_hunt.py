"""Nirvana shirts by Helter Skelter, Black Sheep or Empyre, gathered from every saved crawl (Vinted, Depop, Poshmark).

Usage: python -m inventory_finder.makers_hunt [--dry]
Output: output/makers_hunt/index.html + photos/.
"""
import glob
import re
from pathlib import Path

from . import bands_all_page as A
from . import full_hunt as F

OUT = Path("output/makers_hunt")
MAKERS = [("Helter Skelter", r"helter ?skelter"), ("Black Sheep", r"black ?sheep"), ("Empyre", r"empyre")]


def rows():
    files = [f for f in glob.glob("data/**/*", recursive=True) if f.endswith((".txt", ".json")) and "og_lists" not in f]
    out, seen = [], set()
    for gen in (A.vinted, A.depop, A.poshmark):
        for r in gen(files):
            alt = r.pop("alt", "")
            text = f"{r['title']} {r['brand']} {alt}"
            if r["url"] in seen or not re.search(r"nirvana|cobain", text, re.I):
                continue
            kinds = [n for n, p in MAKERS if re.search(p, text, re.I)]
            if not kinds:
                continue
            seen.add(r["url"])
            level, notes = A.notes_for(r["title"], r["brand"])
            for k in kinds:
                out.append({**r, "kind": k, "level": level, "notes": notes})
    out.sort(key=lambda r: -r["usd"])
    return out


SUB = ("Every Nirvana listing made by Helter Skelter, Black Sheep or Empyre that turned up in any of the saved searches "
       "(Vinted on all its country sites, Depop and Poshmark, Oct to Dec 2026). Only listings whose title or brand "
       "names the maker are here, so a shirt whose seller didn't name the maker isn't. Prices are the seller's price "
       "in USD before fees; some may have sold since. Tap a photo to open the listing.")


def main():
    return F.main(rows(), OUT, "Nirvana by maker", "Nirvana: Helter Skelter, Black Sheep, Empyre", SUB, prefix="mk")


if __name__ == "__main__":
    import sys
    d = rows() if "--dry" in sys.argv else main()
    for r in d:
        print(r["kind"], r["usd"], r["title"][:60])

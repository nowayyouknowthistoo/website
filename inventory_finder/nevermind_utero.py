"""Nirvana Nevermind and In Utero shirts, everything ever collected: a fresh Nevermind / In Utero search on every site
(data/crawl35) plus every earlier crawl and archive. A listing belongs if its title says Nevermind or In Utero (or the
In Utero angel with Nirvana); other prints alongside are fine. Nothing left out for looking modern.

Usage: python -m inventory_finder.nevermind_utero
Output: output/nevermind_utero/index.html + photos/.
"""
import glob
import json
import re
from collections import Counter
from pathlib import Path

from . import full_hunt as F
from . import rhcp_nirvana_all as R
from .art_vu_warhol_all import clothing
from .newest_sort import add_new, patch_page, collapse

OUT = Path("output/nevermind_utero")
NIRV = r"nirv[aâ]na|nievana|nitvana|nirvanna|cobain|\bkurt\b"
BANDS = [
    # "Nevermind" alone is a boot brand, a Drake album, Sex Pistols, Sp5der...: needs Nirvana in the title or a strong clue
    ("Nevermind", rf"(?=.*({NIRV})).*never ?mind|never ?mind.*(199[1-4]|tie.?dye|back ?print|\bband\b)"),
    ("In Utero", rf"in ?utero(?! e ovaie)|({NIRV}).*\bangel|\bangel.*({NIRV})"),
]
JUNK = re.compile(r"bollocks|sex pistols|sp5der|drake|honestly nevermind", re.I)
SUB = ("Nirvana shirts that say Nevermind (the wavy NEVERMIND lettering, the album, front, back or sleeves) or In Utero "
       "(the angel with wings, the circle bootleg and other In Utero designs), with or without other prints: __N__ "
       "listings. Short and long sleeves, tie-dye, any price, nothing taken out for looking modern. A fresh Nevermind / "
       "In Utero search on Vinted (9 country sites), Depop, Poshmark, Mercari US, Leboncoin, Kleinanzeigen, Subito, "
       "Marktplaats and 2dehands on Dec 19, plus every listing from earlier searches since November (marked: may have "
       "sold). Matching is on the title, so check the photos. Sort by newest, highest or lowest price. Prices are the "
       "seller's price in USD before fees. Tap a photo to open the listing.")


def old_files():
    pats = ["data/crawl*/*.txt", "data/depop/*.json", "data/depop/*.txt", "data/vinted/**/*.json", "data/vinted_nov22/*.json",
            "data/hunt_*/*.json", "data/bands90s/*.json", "data/bands90s/*.txt", "data/raw/*.json", "data/raw_bands/*.json"]
    fs = {f for p in pats for f in glob.glob(p, recursive=True)}
    return sorted(f for f in fs if "/crawl35/" not in f)


def rows():
    R.NEW, R.OLD = sorted(glob.glob("data/crawl35/*.txt")), old_files()
    R.clothing = clothing
    R.BANDS, R.BAND_RE = BANDS, [(n, re.compile(p, re.I)) for n, p in BANDS]
    d = [r for r in R.rows() if not JUNK.search(r["title"])]
    for r in d:
        r["notes"] = [n.replace("from an earlier crawl (Dec 12-16), may have sold", "from an earlier search, may have sold")
                      for n in r["notes"]]
    return add_new(d, R.NEW + R.OLD, R.NEW)


def main():
    d = rows()
    n = len({r["url"] for r in d})
    F.main(d, OUT, "Nevermind and In Utero", "Nirvana Nevermind and In Utero shirts", SUB.replace("__N__", f"{n:,}"),
           prefix="nu")
    page = (OUT / "index.html").read_text()
    m = re.search(r",KINDS=(\[[^\]]*\]),DATA=", page)
    order = ["all"] + [b for b, _ in BANDS] + [R.LS, R.SP, R.OVER, R.UNDER]
    have = set(json.loads(m.group(1)))
    page = page[:m.start(1)] + json.dumps([k for k in order if k in have]) + page[m.end(1):]
    (OUT / "index.html").write_text(collapse(patch_page(page)))
    return d


if __name__ == "__main__":
    d = main()
    u = {r["url"]: r for r in d}
    print(len(u), len(d), Counter(r["src"] for r in u.values()).most_common())
    print(Counter(r["kind"] for r in d).most_common())
    print("fresh", sum(1 for r in u.values() if not any("earlier search" in x for x in r["notes"])))

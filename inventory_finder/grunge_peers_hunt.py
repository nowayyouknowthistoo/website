"""Grunge / alt peers of Nirvana, RHCP and Soundgarden, every price: Vinted (all 9 site groups), Depop US and
Poshmark US (data/crawl12). Bands already in full_hunt.py (Alice in Chains, Soundgarden, Pearl Jam, ...) are left out.

Usage: python -m inventory_finder.grunge_peers_hunt [--dry]
Output: output/grunge_peers/index.html + photos/.
"""
import glob
import re
from collections import Counter
from pathlib import Path

from . import bands_all_page as A
from . import full_hunt as F
from .bands90s_hunt import NOT_TOP

OUT = Path("output/grunge_peers")
FILES = glob.glob("data/crawl12/*.txt")
LS = "Long sleeves (all bands)"

BANDS = [
    ("Stone Temple Pilots", r"stone temple pilots|\bstp\b.{0,30}(band|tour|core|purple|9\d)|scott weiland"),
    ("Screaming Trees", r"screaming trees|mark lanegan"),
    ("Mother Love Bone", r"mother love ?bone|andrew wood"),
    ("Temple of the Dog", r"temple of the dog"),
    ("Hole", r"\bhole\b.{0,40}(band|tour|live through this|celebrity skin|pretty on the inside|doll parts|courtney|9\d)"
             r"|courtney love"),
    ("Babes in Toyland", r"babes in toyland|kat bjelland"),
    ("Mad Season", r"(?<!matchbox twenty )(?<!matchbox 20 )mad season\b.{0,40}(band|tour|above|layne|staley|9\d|grunge|rock|shirt|tee)|^mad season$"),
    ("Silverchair", r"silverchair|frogstomp|daniel johns"),
    ("Tad", r"\btad\b.{0,40}(band|tour|sub ?pop|8-way|8 way|inhaler|salem|god'?s balls|9\d|grunge)|sub ?pop.{0,20}\btad\b"),
    ("Melvins", r"melvins|buzz osborne|king buzzo"),
    ("Sonic Youth", r"sonic youth|kim gordon|thurston moore"),
    ("Faith No More", r"faith no more|\bfnm\b|mike patton"),
    ("Primus", r"primus\b.{0,40}(band|tour|sucks|claypool|pork soda|sailing|frizzle|seas of cheese|9\d)|claypool"),
    ("Fishbone", r"fishbone.{0,40}(band|tour|ska|truth|reality|give a monkey|angelo|9\d|8\d)"),
    ("Bush", r"\bbush\b.{0,40}(band|tour|sixteen stone|razorblade|gavin|9\d|grunge|glycerine|machinehead)|gavin rossdale"),
    ("Candlebox", r"candlebox"),
    ("Veruca Salt", r"veruca salt"),
    ("The Breeders", r"\bbreeders\b.{0,40}(band|tour|last splash|cannonball|deal|pod|9\d|rock)|kim deal"),
    ("Toadies", r"toadies|rubberneck"),
    ("Tool", r"\btool\b.{0,40}(band|tour|aenima|ænima|undertow|opiate|lateralus|maynard|9\d|concert|rock)"
             r"|maynard james|(band|vintage|9\d)\s+tool\b"),
    ("The Afghan Whigs", r"afghan whigs|greg dulli"),
    ("Green River", r"green river\b.{0,40}(band|tour|sub ?pop|rehab doll|dry as a bone|grunge|8\d|9\d)"),
    ("Local H", r"local h\b"),
    ("Urge Overkill", r"urge overkill"),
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


SUB = ("Every price, every listing for bands in the Nirvana / Red Hot Chili Peppers / Soundgarden orbit that the "
       "earlier grunge hunt didn't cover: Stone Temple Pilots, Screaming Trees, Mother Love Bone, Temple of the Dog, Hole, "
       "Babes in Toyland, Mad Season, Silverchair, Tad, Melvins, Sonic Youth, Faith No More, Primus, Fishbone, Bush, "
       "Candlebox, Veruca Salt, the Breeders, Toadies, Tool, the Afghan Whigs, Green River, Local H and Urge Overkill. "
       "Read Dec 11, 2026 from Vinted on all of its country sites (priciest first, page after page until the results "
       "stopped naming the band), Depop US (each band, and band + \"vintage\", across four price ranges) and Poshmark US "
       "(priciest first). eBay blocks the reader, so it isn't included. Nothing is left out for looking modern; you decide. "
       "The line under each listing gives the garment and any 90s sign: <b style=\"color:var(--strong)\">strong</b>, "
       "<b style=\"color:var(--maybe)\">possible</b>, or <i>looks modern</i>. Pick <b>90s signs</b> in the era menu "
       "for the likely originals. Prices are the seller's price in USD before fees. Tap a photo to open the listing.")


def main():
    return F.main(rows(), OUT, "Grunge Peers", "Grunge + alt peers: Vinted every country, "
                  "Depop, Poshmark", SUB, prefix="p")


if __name__ == "__main__":
    import sys
    d = rows() if "--dry" in sys.argv else main()
    u = {r["url"]: r for r in d}.values()
    print(len(d), len(u), Counter(r["level"] for r in u), Counter(r["src"] for r in u))
    print(Counter(r["kind"] for r in d).most_common())

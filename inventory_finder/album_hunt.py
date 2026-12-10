"""Nirvana In Utero and Nevermind shirts on every Vinted country site, every price (data/crawl10).

Searches: "nirvana in utero", "nirvana nevermind", "in utero", "nevermind shirt" and "nirvana bootleg" on all 9 Vinted
site groups, priciest first, paging while the results still named the album.

Kept: every listing naming In Utero or Nevermind, plus Nirvana listings that don't name the album but whose photo
shows the Nevermind baby or the In Utero angel (tagged by eye from contact sheets: album_photo_tags.json), plus every
Nirvana bootleg / parking lot / record store / promo listing. Dropped: only listings that say the tag is printed.

Usage: python -m inventory_finder.album_hunt [--dry]
Output: output/album_hunt/index.html + photos/.
"""
import glob
import json
import re
from collections import Counter
from pathlib import Path

from . import bands_all_page as A
from . import full_hunt as F
from .bands90s_hunt import NOT_TOP

OUT = Path("output/album_hunt")
FILES = glob.glob("data/crawl10/*.txt")
PHOTO = json.loads(Path(__file__).with_name("album_photo_tags.json").read_text())

IU = re.compile(r"in ?utero|\butero\b", re.I)
NM = re.compile(r"never ?mind", re.I)
NIRVANA = re.compile(r"nirvana|cobain|kobain", re.I)
BOOT = re.compile(r"bootleg|boot leg|parking ?lot|record (store|shop)|promo\b|promotional|unofficial|fan ?made|"
                  r"geffen|dgc\b|retail", re.I)
PRINTED_TAG = re.compile(r"printed (tag|label)|screen ?printed (tag|label)|print(ed)? on tag|tag ?less|"
                         r"heat ?press(ed)? (tag|label)|étiquette imprimée|etiqueta impresa|bedruckte?s? etikett", re.I)
LS = "Long sleeves (all bands)"
dropped = []


def rows():
    out, seen = [], set()
    for r in A.vinted(FILES):
        text = f"{r['title']} {r['brand']}"
        if r["url"] in seen or r["usd"] > 50000 or A.junk(r["title"], r["brand"]) or NOT_TOP.search(r["title"]):
            continue
        seen.add(r["url"])
        lid = A.listing_id(r["url"])
        kinds = [k for k, p in (("In Utero", IU), ("Nevermind", NM)) if p.search(text)]
        photo = not kinds and lid in PHOTO
        if photo:
            kinds = [PHOTO[lid]]
        boot = NIRVANA.search(text) and BOOT.search(text)
        if boot:
            kinds.append("Bootleg / parking lot / record store")
        if not kinds or not (NIRVANA.search(text) or kinds[0] in ("In Utero", "Nevermind")):
            continue
        if PRINTED_TAG.search(text):
            dropped.append(r["url"])
            continue
        level, notes = A.notes_for(r["title"], r["brand"])
        if F.LONG.search(r["title"]) and "long sleeve" not in notes:
            notes[0] = "long sleeve"
        if photo:
            notes = notes + [f"tagged from photo ({PHOTO[lid]} art; title doesn't say)"]
        for k in kinds:
            out.append({**r, "kind": k, "level": level, "notes": notes})
        if notes[0] == "long sleeve":
            out.append({**r, "kind": LS, "level": level, "notes": notes + [" / ".join(kinds)]})
    out.sort(key=lambda r: -r["usd"])
    return out


SUB = ("Every Nirvana <b>In Utero</b> and <b>Nevermind</b> shirt on Vinted, every price, on all of its country "
       "sites (the 9 site groups cover 27 countries), read Dec 10, 2026. Searched \"nirvana in utero\", \"nirvana "
       "nevermind\", \"in utero\", \"nevermind shirt\" and \"nirvana bootleg\" from the priciest down, page after page "
       "until the results stopped naming the album. Listings that don't name the album but whose photo shows the "
       "swimming baby or the angel are included and marked <i>tagged from photo</i> (__PHOTO__ of them; I tagged "
       "them by eye, so a few calls may be off). <b>Bootleg / parking lot / record store</b> holds every Nirvana "
       "listing whose title says bootleg, parking lot, record store, promo, unofficial or fan made. Only listings "
       "that say the tag is printed were left out (__DROP__ of them); nothing is left out for looking modern, you "
       "decide. The line under each listing gives the garment and any 90s sign: <b style=\"color:var(--strong)\">"
       "strong</b>, <b style=\"color:var(--maybe)\">possible</b>, or <i>looks modern</i>. Prices are the seller's "
       "price in USD before fees. Tap a photo to open the listing.")


def main():
    data = rows()
    photo = len({r["url"] for r in data if any(n.startswith("tagged from photo") for n in r["notes"])})
    sub = SUB.replace("__PHOTO__", str(photo)).replace("__DROP__", str(len(set(dropped))))
    return F.main(data, OUT, "Nirvana In Utero and Nevermind", "Nirvana In Utero + Nevermind: every Vinted "
                  "country, every price", sub, prefix="u")


if __name__ == "__main__":
    import sys
    d = rows() if "--dry" in sys.argv else main()
    print(len(d), len({r["url"] for r in d}), "dropped", len(set(dropped)), Counter(r["level"] for r in d))
    print(Counter(r["kind"] for r in d).most_common())

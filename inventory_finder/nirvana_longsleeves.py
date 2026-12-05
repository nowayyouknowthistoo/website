"""Nirvana / Kurt Cobain long sleeves from the saved Vinted (every site, $50+ and under-$50 crawls) and Depop US pages.

No new fetching: this reads data already in data/vinted/nirv50, data/vinted/nirvU50 and data/depop.
Sleeve prints aren't in most titles, so every long sleeve is kept and the photos decide.

Usage: python -m inventory_finder.nirvana_longsleeves
Output: output/nirvana_longsleeves/index.html + photos/.
"""
import json
import re
from pathlib import Path

from . import depop_nirvana as D
from . import vinted_nirvana2 as V
from .sprites import build as build_sprites
from .vinted_bands import era

OUT = Path("output/nirvana_longsleeves")
LS = re.compile(r"long ?sleeve|longsleeve|\bl/?s\b|manches? longues?|manga larga|langarm|manica lunga|maniche lunghe|"
                r"d[łl]ugi r[eę]kaw|lange mouw|dlouh[ýy] ruk[aá]v|pitkähiha|långärm|langærm|hosszú ujjú|mânec[ăa] lung", re.I)
# Not band merch: other "Nirvana"s, fashion pieces that only borrow the name, bundles.
NOT = re.compile(r"robert plant|manic nirvana|oh polly|dress|saint james|asap|japan style|nothing / nirvana|bik bok|"
                 r"kleiderpaket|field trip|mesh sleeve", re.I)


def rows():
    out, seen = [], set()
    for mode in ("over", "under"):
        items, sites, _ = V.load(mode)
        for iid, x in items.items():
            t = f"{x['title']} {x['brand']}"
            if iid in seen or not re.search(r"nirvana|cobain", x["title"], re.I) or not LS.search(x["title"]) or NOT.search(t):
                continue
            if not x["price"] or x["currency"] not in V.RATE:
                continue
            seen.add(iid)
            s = sorted(sites[iid], key=lambda g: list(V.GROUPS).index(g))
            countries = sorted({c for g in s for c in V.GROUPS[g]}, key=lambda c: V.NAMES[c])
            ship = "Australia: can ship to a UK address" if s[0] == "com.au" else "EU: ships within the EU"
            level, ev, tag = era(x["title"], x["brand"])
            if re.match(r"h&m|divided|gildan|live nation", x["brand"] or "", re.I):
                level = "modern"
            out.append({"title": x["title"], "brand": x["brand"], "size": x["size"], "condition": x["condition"],
                        "usd": round(x["price"] / V.RATE[x["currency"]]), "local": f"{x['price']:g} {x['currency']}",
                        "kind": "Vinted", "level": level, "notes": ev + ([f"{tag} tag"] if tag else []), "image": x["image"],
                        "where": f"{ship} · Seen in {', '.join(V.NAMES[c] for c in countries)}",
                        "url": f"https://www.vinted.{s[0]}{x['path']}"})
    for r in D.rows():
        if (r["kind"] == "long sleeve" or LS.search(r["title"])) and not NOT.search(r["title"]):
            out.append({**r, "kind": "Depop"})
    out.sort(key=lambda r: -r["usd"])
    return out


SUB = ("Every Nirvana and Kurt Cobain long sleeve in the Vinted and Depop pages already saved on Dec 5, 2026, so nothing "
       "new was paid for: Vinted on all 25 EU and Australian sites (the $50+ and under-$50 Nirvana crawls) and Depop US. "
       "Titles rarely say whether the sleeves are printed, so all long sleeves are shown; check the photos. Prices are the "
       "seller's price before fees, in USD. The line under each listing gives any 90s sign in the title or tag: "
       "<b style=\"color:var(--strong)\">strong</b>, <b style=\"color:var(--maybe)\">possible</b>, or <i>looks modern</i>. "
       "Tap a photo to open the listing.")


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    build_sprites(data, OUT / "photos", prefix="ls")
    data = [r for r in data if r.get("sprite")] + [r for r in data if not r.get("sprite")]
    for r in data:
        r.pop("image", None)
    page = Path(__file__).with_name("list_page.html").read_text()
    page = (page.replace("__TITLE__", "Nirvana Long Sleeves").replace("__HEAD__", json.dumps("Nirvana long sleeves: Vinted + Depop"))
            .replace("__SUB__", json.dumps(SUB)).replace("__KINDS__", json.dumps(["all", "Vinted", "Depop"]))
            .replace("__DATA__", json.dumps(data).replace("</", "<\\/")))
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    from collections import Counter
    d = main()
    print(len(d), Counter(r["kind"] for r in d), Counter(r["level"] for r in d), sum(1 for r in d if r.get("sprite")), "with photos")

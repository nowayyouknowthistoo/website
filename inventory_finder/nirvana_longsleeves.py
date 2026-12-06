"""Nirvana / Kurt Cobain long sleeves from the saved Vinted (every site, $50+ and under-$50 crawls) and Depop US pages.

No new fetching: this reads data already in data/vinted/nirv50, data/vinted/nirvU50 and data/depop.
Sleeve prints aren't in most titles, so every long sleeve is kept and the photos decide.

Usage: python -m inventory_finder.nirvana_longsleeves
Output: output/nirvana_longsleeves/index.html + photos/.
"""
import glob
import json
import re
from collections import defaultdict
from pathlib import Path

from . import depop_nirvana as D
from . import vinted_nirvana2 as V
from .sprites import build as build_sprites
from .vinted_bands import era
from .vinted_parse import parse

OUT = Path("output/nirvana_longsleeves")
LS = re.compile(r"\blong$|long ?sleeve|longsleeve|\bl/?s\b|manches? longues?|manga larga|langarm|manica lunga|maniche lunghe|"
                r"d[łl]ugi r[eę]kaw|lange mouw|dlouh[ýy] ruk[aá]v|pitkähiha|långärm|langærm|hosszú ujjú|mânec[ăa] lung", re.I)
GROUPS = {**V.GROUPS, "co.uk": ["co.uk"], "com": ["com"]}
NAMES = {**V.NAMES, "co.uk": "UK", "com": "USA"}
RATE = {**V.RATE, "£": .75, "$": 1.0}
SHIP = {"co.uk": "UK site: ships within the UK", "com": "US site: ships within the US", "com.au": "Australia: can ship to a UK address"}
# Not band merch: other "Nirvana"s, fashion pieces that only borrow the name, bundles.
NOT = re.compile(r"robert plant|manic nirvana|oh polly|dress|saint james|asap|japan style|nothing / nirvana|bik bok|"
                 r"kleiderpaket|field trip|mesh sleeve", re.I)


def ls_searches():
    """Long-sleeve searches (Dec 6): every site incl. UK / US. Returns items, sites."""
    items, sites = {}, defaultdict(set)
    for f in glob.glob("data/vinted/ls/*.txt"):
        for r in json.load(open(f)).get("results", []):
            m = re.search(r"vinted\.([a-z.]+)/", r["url"])
            if not m or m.group(1) not in GROUPS:
                continue
            for iid, it in parse(r["text"], m.group(1)).items():
                sites[iid].add(m.group(1))
                items.setdefault(iid, it)
    return items, sites


def rows():
    out, seen = [], set()
    sources = [(V.load(m)[:2], False) for m in ("over", "under")] + [(ls_searches(), True)]
    for (items, sites), ls_search in sources:
        for iid, x in items.items():
            t = f"{x['title']} {x['brand']}"
            if iid in seen or not re.search(r"nirvana|cobain", t if ls_search else x["title"], re.I) or NOT.search(t):
                continue
            says = bool(LS.search(x["title"]))
            if not says:
                continue   # long-sleeve searches also return tees / hoodies / jackets: keep only titles that say it
            if not x["price"] or x["currency"] not in RATE:
                continue
            seen.add(iid)
            s = sorted(sites[iid], key=lambda g: list(GROUPS).index(g))
            countries = sorted({c for g in s for c in GROUPS[g]}, key=lambda c: NAMES[c])
            ship = SHIP.get(s[0], "EU: ships within the EU")
            level, ev, tag = era(x["title"], x["brand"])
            if re.match(r"h&m|divided|gildan|live nation", x["brand"] or "", re.I):
                level = "modern"
            out.append({"title": x["title"], "brand": x["brand"], "size": x["size"], "condition": x["condition"],
                        "usd": round(x["price"] / RATE[x["currency"]]), "local": f"{x['price']:g} {x['currency']}",
                        "kind": "Vinted", "level": level,
                        "notes": ev + ([f"{tag} tag"] if tag else []), "image": x["image"],
                        "where": f"Vinted · {ship} · Seen in {', '.join(NAMES[c] for c in countries)}",
                        "url": f"https://www.vinted.{s[0]}{x['path']}"})
    for r in D.rows():
        if NOT.search(r["title"]):
            continue
        if r["kind"] == "long sleeve" or LS.search(r["title"]):
            out.append({**r, "kind": "Depop", "where": "Depop US · ships within the US"})

    out.sort(key=lambda r: -r["usd"])
    return out


SUB = ("Nirvana and Kurt Cobain long sleeves on Vinted (all 25 EU and Australian sites plus the UK and US sites) and "
       "Depop US. Read Dec 5–6, 2026 from the Nirvana crawls plus long-sleeve searches (nirvana / kurt cobain long sleeve, "
       "longsleeve, manches longues, langarm, manica lunga, długi rękaw), using only the free fetch allowance. Only "
       "listings whose title says long sleeve are kept; the searches also return tees, hoodies and jackets. Whether the "
       "sleeves are printed is for the photos. Prices are the "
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

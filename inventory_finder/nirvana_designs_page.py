"""Live listings for the Nirvana / Kurt Cobain designs in data/nirvana_designs.json (from the @rannataraoaoa screenshots).

Reads the design searches (data/vinted/designs: one search per design on all 9 Vinted site groups incl. UK / US, plus
Depop US, Dec 6 2026, free allowance) and also every Nirvana page already saved (Vinted crawls, long-sleeve searches,
Depop), then files a listing under a design only when its title names that design. Vinted and Depop keyword search is
loose, so the title rule is what decides.

Usage: python -m inventory_finder.nirvana_designs_page
Output: output/nirvana_designs/index.html + photos/.
"""
import glob
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from . import depop_nirvana as D
from . import vinted_nirvana2 as V
from .sprites import build as build_sprites
from .vinted_bands import NOT_APPAREL, TAG_GONE, era
from .vinted_parse import parse

OUT = Path("output/nirvana_designs")
GROUPS = {**V.GROUPS, "co.uk": ["co.uk"], "com": ["com"]}
NAMES = {**V.NAMES, "co.uk": "UK", "com": "USA"}
RATE = {**V.RATE, "£": .75, "$": 1.0}
SHIP = {"co.uk": "UK site: ships within the UK", "com": "US site: ships within the US", "com.au": "Australia: can ship to a UK address"}
# design name (short) -> title pattern; first match wins, so the specific ones come first
DESIGNS = [
    ("Concert Against Hate / No on 9", r"concert against hate|no on 9"),
    ("Rock for Choice 1991", r"rock for choice"),
    ("Houston 1993 / Breeders / Shonen Knife", r"astro arena|shonen knife|houston"),
    ("Reading Festival 1992", r"reading (festival )?(19)?92|reading festival"),
    ("In Utero tour with Butthole Surfers / Chokebore", r"butthole surfers|chokebore"),
    ("Cellar Door In Utero Tour 93", r"cellar door"),
    ("Magnet Promotion Nevermind tour", r"magnet promo"),
    ("Local Crew", r"local crew|\bcrew\b"),
    ("Nevermind tracklist / receipt", r"track ?list|receipt"),
    ("Set-list / Helter Skelter", r"set ?list|helter skelter"),
    ("Fudge Packin / Sub Pop", r"fudge|crack smok|satan worship|sub ?pop"),
    ("Vestibule / Dante", r"vestibule|dante|circles of hell"),
    ("Hypno spiral", r"spiral|hypno"),
    ("Anatomy man", r"anatom|transparent man"),
    ("In Concert doll / angel", r"in concert|\bdoll\b"),
    ("Incesticide", r"incesticide|insecticide"),
    ("Seahorse / Pennyroyal", r"sea ?horse|pennyroyal"),
    ("Beauty and Power / Wishkah / Sliver / Unplugged", r"beauty and power|wishkah|sliver|unplugged|live in new york"),
    ("North American tour", r"north america"),
    ("In Utero world tour 1993", r"world tour|in utero tour|tour (19)?9[34]"),
    ("In Utero navy / flowers", r"in utero.*(navy|flower|f(o)?etus)|(navy|flower).*in utero"),
    ("In Utero angel 1993", r"in utero|\bangel\b"),
    ("Bleach", r"\bbleach\b"),
    ("Nevermind green / blue logo", r"nevermind.*(green|blue|turquoise)|(green|blue|turquoise).*nevermind"),
    ("Nevermind baby / album cover", r"nevermind|\bbaby\b"),
    ("Band photo", r"band photo|group photo|photo tee|three faces|band tee.*photo"),
    ("Smiley", r"smiley|smile"),
    ("Newspaper / Dead at 27 / vigil", r"newspaper|dead at 27|stipe|6000 fans|hesitant poet"),
    ("Icon / Warhol pop art", r"\bicon\b|warhol|pop ?art"),
    ("Purple ribbon memorial", r"ribbon"),
    ("Kurt Cobain 1967–1994 memorial", r"1967|memorial|kurt d\.? cobain|r\.?i\.?p\.? kurt|in memory"),
]
DES = [(n, re.compile(p, re.I)) for n, p in DESIGNS]
# Designs printed endlessly since the 90s: there only listings with a 90s sign in the title or tag are kept.
COMMON = {"Smiley", "In Utero angel 1993", "Nevermind baby / album cover", "Bleach", "Beauty and Power / Wishkah / Sliver / Unplugged"}
NIRV = re.compile(r"nirvana|cobain", re.I)
NOT = re.compile(r"robert plant|manic nirvana|oh polly|saint james|asap|japan style|bik bok|kleiderpaket|field trip|"
                 r"number \(?n\)?ine|undercover|swarovski|ixon|vinyle?|disque|\b33t\b|\blp\b|\bcd\b|poster|cassette", re.I)


def design_of(title):
    return next((n for n, p in DES if p.search(title)), None)


def vinted_items():
    items, sites = {}, defaultdict(set)
    files = glob.glob("data/vinted/designs/*.txt") + glob.glob("data/vinted/ls/*.txt") + \
        glob.glob("data/vinted/nirv50/*.json") + glob.glob("data/vinted/nirvU50/*.json")
    for f in files:
        for r in json.load(open(f)).get("results", []):
            m = re.search(r"vinted\.([a-z.]+)/", r["url"])
            if not m or m.group(1) not in GROUPS:
                continue
            for iid, it in parse(r["text"], m.group(1)).items():
                sites[iid].add(m.group(1))
                items.setdefault(iid, it)
    return items, sites


def rows():
    out = []
    items, sites = vinted_items()
    for iid, x in items.items():
        title, brand = x["title"], x["brand"]
        if not NIRV.search(title) or NOT.search(f"{title} {brand}") or NOT_APPAREL.search(title) or V.BAD_WORD.search(title):
            continue
        d = design_of(title)
        if not d or not x["price"] or x["currency"] not in RATE:
            continue
        level, ev, tag = era(title, brand)
        notes = ev + ([f"{tag} tag"] if tag and f"{tag} tag".lower() not in " ".join(ev).lower() else [])
        if re.search(r"bootleg", title, re.I) and "bootleg" not in notes:
            notes.append("bootleg")
        if TAG_GONE.search(title):
            notes.append("tag removed")
        s = sorted(sites[iid], key=lambda g: list(GROUPS).index(g))
        countries = sorted({c for g in s for c in GROUPS[g]}, key=lambda c: NAMES[c])
        out.append({"title": title, "brand": brand, "size": x["size"], "condition": x["condition"],
                    "usd": round(x["price"] / RATE[x["currency"]]), "local": f"{x['price']:g} {x['currency']}",
                    "kind": d, "level": level, "notes": notes, "image": x["image"],
                    "where": f"Vinted · {SHIP.get(s[0], 'EU: ships within the EU')} · Seen in {', '.join(NAMES[c] for c in countries)}",
                    "url": f"https://www.vinted.{s[0]}{x['path']}"})
    for r in D.rows():
        d = design_of(r["title"])
        if d and not NOT.search(r["title"]):
            out.append({**r, "kind": d, "where": "Depop US · ships within the US"})
    out = [r for r in out if r["kind"] not in COMMON or r["level"] in ("strong", "possible")]
    out.sort(key=lambda r: -r["usd"])
    return out


SUB = ("Live listings for the designs learned from the @rannataraoaoa collection, on Vinted (all 25 EU and Australian "
       "sites plus the UK and US sites) and Depop US. One search per design on Dec 6, 2026 using only the free fetch "
       "allowance, plus every Nirvana page already saved. A listing is filed under a design only when its title names "
       "it (\"vestibule\", \"seahorse\", \"1967\"…), so a shirt with a plain title won't show here; the passed-on pages "
       "have those. For the designs reprinted endlessly (smiley, In Utero angel, Nevermind baby, Bleach, Sliver / "
       "Unplugged) only listings with a 90s sign in the title or tag are kept. Pick a design with the buttons. The line under each listing gives any 90s sign in the title or tag: "
       "<b style=\"color:var(--strong)\">strong</b> (vintage 90s, single stitch, Giant / Brockum / Screen Stars tag, made "
       "in USA), <b style=\"color:var(--maybe)\">possible</b> (a 199x date, memorial, bootleg wording), or <i>looks modern"
       "</i>. Reprints of these designs are common, so check tags and photos. Prices are the seller's price before fees, "
       "in USD. Tap a photo to open the listing.")


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    build_sprites(data, OUT / "photos", prefix="des")
    data = [r for r in data if r.get("sprite")] + [r for r in data if not r.get("sprite")]
    for r in data:
        r.pop("image", None)
    kinds = [k for k, _ in Counter(r["kind"] for r in data).most_common()]
    page = Path(__file__).with_name("list_page.html").read_text()
    page = (page.replace("__TITLE__", "Nirvana Designs").replace("__HEAD__", json.dumps("Nirvana designs from the collection: live listings"))
            .replace("__SUB__", json.dumps(SUB)).replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data).replace("</", "<\\/")))
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    import sys
    d = rows() if "--dry" in sys.argv else main()
    print(len(d), Counter(r["level"] for r in d), sum(1 for r in d if r.get("sprite")), "with photos")
    for k, n in Counter(r["kind"] for r in d).most_common():
        print(n, k)

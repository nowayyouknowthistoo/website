"""Sade clothing on every Vinted site (the 25 EU/AU country sites plus the UK and US), with photos and a 90s label.

Plain "sade" mostly finds YSL "Sade" bags and Rat & Boa "Sade" dresses, so the crawl used merch searches (sade shirt /
adu / love deluxe / tour / hoodie / vintage, pages 1-2) and this keeps listings whose title or brand names Sade.

Usage: python -m inventory_finder.vinted_sade [--dry]
Input: data/vinted/sade/ (saved search pages). Output: output/vinted_sade/index.html + photos/.
"""
import glob
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

from .sprites import build as build_sprites
from .vinted_bands import NOT_APPAREL, TAG_GONE, era
from .vinted_nirvana import GROUPS, KIND, NAMES, RATE
from .vinted_parse import parse

OUT = Path("output/vinted_sade")
GROUPS = {**GROUPS, "co.uk": ["co.uk"], "com": ["com"]}
NAMES = {**NAMES, "co.uk": "UK", "com": "USA"}
RATE = {**RATE, "£": .75, "$": 1.0}     # USD rates, Dec 2026 (GBP approximate)
NOT_SADE = re.compile(r"saint laurent|\bysl\b|rat ?(&|and) ?boa|\btube\b|\bbag\b|marquis|\bde sade\b|norwegian rain|"
                      r"maximilian davis|emestudio|salsa|slip dress|\bdress\b|pochette|clutch|heels?\b|mules?\b|sandals?|\bjeans?\b|"
                      r"gown|\bcoat\b|kurtka|takki|jakke|\bwig\b|\bhair\b|kożuch|płaszcz|monedero|bolso|borsa|collar|"
                      r"halter|hochzeit|bindalli|kleid|leather jacket|ronny kobo|alice \+ olivia|dear frances|canada goose|livres?\b|veste de travail|jumpsuit|pull orange", re.I)
SHIP = {"co.uk": "UK site: ships within the UK", "com": "US site: ships within the US",
        "com.au": "Australia: can ship to a UK address"}


def load():
    items, sites = {}, defaultdict(set)
    for f in glob.glob("data/vinted/sade/*.json"):
        for r in json.load(open(f)).get("results", []):
            site = re.search(r"vinted\.([a-z.]+)/", r["url"]).group(1)
            if site not in GROUPS:
                continue
            for iid, it in parse(r["text"], site).items():
                sites[iid].add(site)
                items.setdefault(iid, it)
    return items, sites


def rows():
    items, sites = load()
    out = []
    for iid, x in items.items():
        title, brand = x["title"], x["brand"]
        t = f"{title} {brand}"
        if not x["price"] or x["currency"] not in RATE or not re.search(r"\bsade\b", title, re.I):
            continue
        if NOT_SADE.search(t) or NOT_APPAREL.search(title):
            continue
        level, ev, tag = era(title, brand)
        if re.match(r"supreme|gildan|h&m|zara|bershka|pull", brand or "", re.I):
            level = "modern"
        notes = ev + ([f"{tag} tag"] if tag and f"{tag} tag".lower() not in " ".join(ev).lower() else [])
        if re.search(r"bootleg", title, re.I) and "bootleg" not in notes:
            notes.append("bootleg")
        if re.search(r"concert|tour", title, re.I):
            notes.append("tour")
        if TAG_GONE.search(title):
            notes.append("tag removed")
        s = sorted(sites[iid], key=lambda g: list(GROUPS).index(g))
        countries = sorted({c for g in s for c in GROUPS[g]}, key=lambda c: NAMES[c])
        ship = SHIP.get(s[0], "EU: ships within the EU")
        out.append({"title": title, "brand": brand, "size": x["size"], "condition": x["condition"],
                    "usd": round(x["price"] / RATE[x["currency"]]), "local": f"{x['price']:g} {x['currency']}",
                    "kind": next(k for k, p in KIND if re.search(p, title, re.I)), "level": level, "notes": notes,
                    "image": x["image"], "where": f"{ship} · Seen in {', '.join(NAMES[c] for c in countries)}",
                    "url": f"https://www.vinted.{s[0]}{x['path']}"})
    out.sort(key=lambda r: -r["usd"])
    return out


SUB = ("Sade clothing on every Vinted site: the 25 EU and Australian country sites plus the UK and US, read Dec 5, 2026. "
       "Searched: sade shirt, sade adu, sade love deluxe, sade tour, sade hoodie, sade vintage. Plain \"sade\" was "
       "skipped because it mostly finds YSL \"Sade\" bags and Rat &amp; Boa \"Sade\" dresses; those are removed. "
       "Prices are the seller's price before Vinted's buyer fee, in USD (pounds at about $1.33). The line under each "
       "listing says whether the title or tag shows a 90s sign: <b style=\"color:var(--strong)\">strong</b> (vintage "
       "90s, single stitch, an old tag such as Giant / Brockum / Screen Stars, made in USA) or <b style=\"color:"
       "var(--maybe)\">possible</b> (a 199x date, a weaker old-tag hint), or <i>looks modern</i> (reprint, y2k, "
       "Supreme, Gildan). Each card says which site it's on and where it can ship. Tap a photo to open the listing.")


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    build_sprites(data, OUT / "photos", prefix="sade")
    data = [r for r in data if r.get("sprite")] + [r for r in data if not r.get("sprite")]
    for r in data:
        r.pop("image")
    page = Path(__file__).with_name("list_page.html").read_text()
    page = (page.replace("__TITLE__", "Vinted Sade").replace("__HEAD__", json.dumps("Sade on Vinted, every site"))
            .replace("__SUB__", json.dumps(SUB)).replace("__KINDS__", json.dumps(["all", "tee", "long sleeve", "hoodie / sweat", "hat"]))
            .replace("__DATA__", json.dumps(data).replace("</", "<\\/")))
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    from collections import Counter
    d = rows() if "--dry" in sys.argv else main()
    print(len(d), Counter(r["level"] for r in d), Counter(r["where"].split(":")[0] for r in d), sum(1 for r in d if r.get("sprite")), "with photos")

"""Nirvana band clothing priced $50+ on every Vinted country site except the US and UK, with photos.

Input: data/vinted/listings.json (built by vinted_parse from apparel-filtered, price-banded searches).
Vinted sites share listings in groups, so one site was read per group and each listing is shown with every
country in its group. Output: output/vinted/nirvana.html with photo sheets in output/vinted/photos/.
"""
import json
import re
from pathlib import Path

from .sprites import build as build_sprites

OUT = Path("output/vinted")
# USD rates, Dec 4 2026
RATE = {"€": .92584, "A$": 1.5225, "Kč": 22.589, "kr": 6.9189}
GROUPS = {"de": ["at", "be", "de", "es", "fr", "it", "lu", "nl"], "cz": ["cz", "hr", "hu", "pl", "ro", "si", "sk"],
          "dk": ["dk", "ee", "fi", "lt", "lv", "se"], "com.au": ["com.au"], "gr": ["gr"], "ie": ["ie"], "pt": ["pt"]}
NAMES = {"at": "Austria", "be": "Belgium", "de": "Germany", "es": "Spain", "fr": "France", "it": "Italy", "lu": "Luxembourg",
         "nl": "Netherlands", "cz": "Czechia", "hr": "Croatia", "hu": "Hungary", "pl": "Poland", "ro": "Romania",
         "si": "Slovenia", "sk": "Slovakia", "dk": "Denmark", "ee": "Estonia", "fi": "Finland", "lt": "Lithuania",
         "lv": "Latvia", "se": "Sweden", "com.au": "Australia", "gr": "Greece", "ie": "Ireland", "pt": "Portugal"}

# "Nirvana" is also a model name (Swarovski rings, IXON moto jackets, ski coats, dresses): drop those.
BAD_BRAND = re.compile(r"swarovski|ixon|mammut|aupen|pat mcgrath|belstaff|milla nova|stone paris|avant garde|number \(n\)ine"
                       r"|rev'?it|dainese|alpinestars|furygan|bering|segura|pandora|kenzo|zara|mango|lancel|vanessa bruno"
                       r"|sezane|moncler|tod's|stradivarius|bershka|massimo|ba&sh|marion martigny|pretty green", re.I)
BAD_WORD = re.compile(r"\b(ring|rings|bague|anello|anillo|pierścionek|bracelet|bransoletka|necklace|collier|naszyjnik|pendant"
                      r"|kolczyki|earrings|boucles|motocykl|motorrad|moto|ski|doudoune|manteau|parka|blouson|veste|giacca"
                      r"|chaqueta|cappotto|abrigo|kurtka|jacke|jacket|mantel|jakke|takki|brautkleid|wedding|robe|dress|vestido"
                      r"|sukienka|kleid|perfume|parfum|eyeshadow|palette|lunettes|sunglasses|sac|bag|torebka|bolso|borsa|zaino"
                      r"|backpack|wallet|portafoglio|poster|notebook|pasek|belt|patch|backpatch|parche|shoes|chaussures"
                      r"|sneakers|boots|bottes|converse|vans|pantalon|jeans|trousers|spodnie|skirt|jupe|gonna|falda|bikini"
                      r"|swimsuit|maillot|outfit|vinyl|cd|lp|blazer mid|dunk|skate shoe)\b", re.I)
OTHER_BAND = re.compile(r"metallica|smashing pumpkins|foo fighters|pearl jam|type o|soundgarden|alice in chains|guns|hendrix", re.I)
OWN = re.compile(r"cobain|nevermind|utero|bleach|incesticide|unplugged|smiley|sliver|heart.?shaped", re.I)
BAND = re.compile(r"cobain|nevermind|utero|bleach|incesticide|unplugged|smiley|sub ?pop|grohl|heart.?shaped|teen spirit"
                  r"|lithium|sliver|band|grunge|tour|giant|brockum|winterland|single stitch|bootleg|merch|vintage|90s|90's"
                  r"|199\d|rock|concert|tee|t-?shirt|shirt|tričko|tricko|koszulka|camiseta|camisola|t-paita|trøje|maglietta"
                  r"|maglia|hoodie|bluza|sweat|crewneck|long ?sleeve|felpa|sudadera|mikina|pulover|tröja|cap|snapback", re.I)
KIND = [("hat", r"\bcap\b|snapback|casquette|bonnet|beanie|cappello|gorra|czapka|kšiltovka"),
        ("hoodie / sweat", r"hoodie|sweat|crewneck|bluza|felpa|sudadera|mikina|pulover|tröja|pullover|capuche|kapuz|jumper"
                           r"|huppari|vest|gilet|kamizelka|polaire"),
        ("long sleeve", r"long ?sleeve|longsleeve|manches longues|manga larga|langarm"),
        ("tee", r"")]


def rows():
    out = []
    for x in json.load(open("data/vinted/listings.json")).values():
        t = x["title"] + " " + x["brand"]
        if not re.search(r"nirvana|cobain", t, re.I) or not x["price"]:
            continue
        if BAD_BRAND.search(x["brand"]) or BAD_WORD.search(x["title"]) or not BAND.search(t):
            continue
        if OTHER_BAND.search(x["title"]) and not OWN.search(x["title"]) and not x["title"].lower().startswith("nirvana"):
            continue
        usd = round(x["price"] / RATE[x["currency"]])
        if usd < 50:
            continue
        kind = next(k for k, p in KIND if re.search(p, x["title"], re.I))
        sites = sorted({c for s in x["sites"] for c in GROUPS[s]}, key=lambda c: NAMES[c])
        out.append({"title": x["title"], "brand": x["brand"], "size": x["size"], "condition": x["condition"],
                    "usd": usd, "local": f"{x['price']:g} {x['currency']}", "kind": kind, "image": x["image"],
                    "url": f"https://www.vinted.{x['sites'][0]}{x['path']}", "countries": [NAMES[c] for c in sites]})
    out.sort(key=lambda r: -r["usd"])
    return out


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    build_sprites(data, OUT / "photos")
    data = [r for r in data if r.get("sprite")] + [r for r in data if not r.get("sprite")]
    for r in data:
        r.pop("image")
    page = Path(__file__).with_name("vinted_nirvana.html").read_text().replace("__DATA__", json.dumps(data).replace("</", "<\\/"))
    (OUT / "nirvana.html").write_text(page)
    return data


if __name__ == "__main__":
    d = main()
    from collections import Counter
    print(len(d), Counter(r["kind"] for r in d), sum(1 for r in d if r.get("sprite")), "with photos")

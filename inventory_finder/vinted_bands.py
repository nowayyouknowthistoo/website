"""Red Hot Chili Peppers / Soundgarden / Smashing Pumpkins / Dinosaur Jr clothing on the 25 non-US/UK Vinted sites.

Same scope as the Nirvana $50+ list (vinted_nirvana.py): plain band-name searches ("red hot chili peppers", "rhcp",
"soundgarden", "smashing pumpkins", "dinosaur jr"), clothing categories, one site read per country group. Each
listing also gets the 90s evidence label from the Nirvana 90s work (vinted_90s.py), read from the title and the tag
brand: strong / possible / no clue / looks modern.

Usage: python -m inventory_finder.vinted_bands [over|under]   (over = $50 and up, under = below $50)
Input: data/vinted/bands50/ or data/vinted/bandsU50/ (saved search pages). Output: output/vinted_bands/<mode>.html.
"""
import glob
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

from .sprites import build as build_sprites
from .vinted_90s import MODERN, MODERN_BRAND, STRONG_TAG, TAG_BRANDS, TAG_GONE, TITLE_EV
from .vinted_nirvana import GROUPS, NAMES, RATE
from .vinted_parse import parse

OUT = Path("output/vinted_bands")
BANDS = {
    "Red Hot Chili Peppers": (r"red ?hot ?chil+i ?pep+ers?|\brhcp\b|chil+i ?peppers",
                              r"blood ?sugar|californication|mother'?s milk|one hot minute|freaky styley|uplift mofo|"
                              r"abbey road|by the way|stadium arcadium|flea|kiedis|frusciante"),
    "Soundgarden": (r"sound ?garden", r"badmotorfinger|superunknown|down on the upside|louder than love|ultramega|"
                                      r"chris cornell|cornell"),
    "Smashing Pumpkins": (r"smashing ?pumpkins?", r"siamese dream|mellon ?collie|\bgish\b|\badore\b|machina|zero|corgan"),
    "Dinosaur Jr": (r"dinosaur ?jr|dinosaur junior", r"green mind|where you been|without a sound|living all over me|"
                                                     r"j ?mascis|\bbug\b|\bfarm\b"),
}
OTHER_BAND = re.compile(r"nirvana|cobain|pearl jam|alice in chains|metallica|foo fighters|guns n|slipknot|korn|"
                        r"pantera|slayer|megadeth|green day|sonic youth|mudhoney|the cure|u2\b|grateful dead|bon jovi", re.I)
# not clothing (or not tops/jackets/hats): Vinted's clothing categories also hold shoes, trousers, jewellery
NOT_APPAREL = re.compile(r"\b(ring|rings|necklace|pendant|bracelet|earrings|poster|wallet|patch|backpatch|pin|badge|vinyl|"
                         r"cd|lp|cassette|mug|sticker|buckle|sunglasses|shoes|sneakers|boots|converse|vans|watch|bag|"
                         r"backpack|tote|jeans|pants|trousers|shorts|skirt|blanket|flag|tapestry|book|magazine|lighter|"
                         r"keychain|socks|spodnie|pantalon|pantaloni|hose|bukser|calças|calcoes|kalhoty|leggings|"
                         r"boxers?|briefs?|underwear|bikini|swimsuit|zapatillas|trainers|dunks?|buty|basket|superstar|"
                         r"bañador|boardshorts?|costume|maillot de bain|swim|photo|coa|signed|autograph|nike sb|shoes?|short(?![- ]?sle)|shorts|collier|inches|kassit|kazeta|cassette|abito|carnevale|pet|dog|cat|spilla|portachiavi|llavero|schlüsselanhänger|dress|vestido|sukienka|kleid|robe|mask|maske|mascarilla|scarf|bufanda|sciarpa|towel|pillow|cushion|tornazsák|sacca|zainetto|tas|naszywka|odznak|pins|porte-clé|gravure|fascia|ardoise)\b", re.I)
MODERN_TOUR = re.compile(r"unlimited love|dream canteen|i'?m with you|getaway|stadium arcadium|by the way|"
                         r"king animal|anniversary|30 years|limited edition|\bhuf\b|levi'?s|billabong|adidas|"
                         r"shiny and oh so bright|atum|cyr|oceania|zeitgeist|"
                         r"\b20[0-2]\d\b|\b(19)?6[0-9]-?20|2000s|\b00s\b|y2k", re.I)
KIND = [("hat", r"\bcap\b|snapback|\bhat\b|beanie|casquette|cappello|gorra|czapka|kšiltovka|bonnet"),
        ("jacket", r"jacket|jacke|veste|giacca|chaqueta|kurtka|jakke|takki|bunda|blouson|bomber|windbreaker|coach"),
        ("hoodie / sweat", r"hoodie|sweat|crewneck|bluza|felpa|sudadera|mikina|pulover|tröja|pullover|capuche|kapuz|"
                           r"jumper|huppari|fleece|zip"),
        ("long sleeve", r"long ?sleeve|longsleeve|manches? longues?|manga larga|langarm|\bls\b|manica lunga"),
        ("jersey", r"jersey|maillot|basketball"),
        ("tee", r"")]
# seller wording for the 90s / 80s in the languages these sites use, plus tag names sellers type in the title
EXTRA_EV = [("90s", r"(vintage|vtg|original|true|late|early|mid)\W+(19)?90'?s|(19)?90'?s\W+(vintage|original|tour|era|band)|"
                    r"\b(lata|anni|années|annees|años|anos|jaren|år)\W+(19)?90|\b90er|\b(19)?90'?s$"),
            ("80s", r"\b(19)?80'?s\b|\blata 80|\banni 80|\bannées 80|\b198\d\b"),
            ("Spring Ford tag", r"spring ford"), ("JTS tag", r"\bjts\b"), ("euro bootleg", r"euro ?boot"),
            ("Sierra Teez tag", r"sierra tee"), ("says 90s", r"\b(19)?90'?s\b")]
MODERN_BRAND2 = re.compile(r"^(jhk|lefties|stradivarius|mango|reserved|sinsay|house|cropp|c&a|kiabi|lc waikiki|terranova|tally weijl|odeeh|huf|saint|christian benner|billabong|adidas|nike|levi'?s|emerica|the roxx|almost)", re.I)
HARD = {"80s", "Spring Ford tag", "Sierra Teez tag", "90s", "single stitch", "Giant tag", "Brockum", "Winterland", "Screen Stars", "euro tag", "made in USA", "Hanes Beefy"}


def load(mode):
    items, sites = {}, defaultdict(set)
    for f in glob.glob(f"data/vinted/{'bands50' if mode == 'over' else 'bandsU50'}/*.json"):
        for r in json.load(open(f)).get("results", []):
            site = re.search(r"vinted\.([a-z.]+)/", r["url"]).group(1)
            for iid, it in parse(r["text"], site).items():
                sites[iid].add(site)
                items.setdefault(iid, it)
    return items, sites


def band_of(title, brand):
    found = [b for b, (name, _) in BANDS.items() if re.search(name, title, re.I)]
    if not found:   # band only in the brand field (the seller picked the band as "brand") + an album/member in the title
        found = [b for b, (name, own) in BANDS.items() if re.search(name, brand, re.I) and re.search(own, title, re.I)]
    return found


def era(title, brand):
    """90s evidence from the title and tag brand, same rules as the Nirvana 90s list (no description pass here)."""
    title = title.replace("’", "'").replace("‘", "'")
    if MODERN.search(title) or MODERN_TOUR.search(title) or (MODERN_BRAND.search(brand) and not re.match(r"tultex", brand, re.I)) or MODERN_BRAND2.search(brand):
        return "modern", [], ""
    ev = [n for n, p in TITLE_EV if re.search(p, title, re.I) and n not in ("Tultex", "memorial 1994")]
    ev += [n for n, p in EXTRA_EV if re.search(p, title, re.I) and n not in ev]
    if "90s" in ev and "says 90s" in ev:
        ev.remove("says 90s")
    tag = brand if TAG_BRANDS.search(brand or "") and not re.match(r"tultex", brand, re.I) else ""
    vint = bool(re.search(r"vintage|vtg|\bold\b|vintag", title, re.I))
    hard = [e for e in ev if e in HARD]
    if hard or STRONG_TAG.search(brand or "") or ("Anvil" in ev + [tag] and vint) or ("Fruit of the Loom" in ev and vint):
        return "strong", ev, tag
    if (tag and vint) or (ev and vint) or (TAG_GONE.search(title) and vint) or (tag and ev) or "dated 199x" in ev \
            or "euro bootleg" in ev or "says 90s" in ev or "JTS tag" in ev:
        return "possible", ev, tag
    return "none", ev, tag


def rows(mode):
    items, sites = load(mode)
    out = []
    for iid, x in items.items():
        title, brand = x["title"], x["brand"]
        if not x["price"] or NOT_APPAREL.search(title):
            continue
        bands = band_of(title, brand)
        if not bands:
            continue
        own = any(re.search(BANDS[b][1], title, re.I) for b in bands)
        if OTHER_BAND.search(title) and not own and not re.match(BANDS[bands[0]][0], title.strip(" '\"“”-"), re.I) \
                and not re.search(r"vintage|vtg", title[:12], re.I):
            continue   # keyword-stuffed listing for another band
        usd = round(x["price"] / RATE[x["currency"]])
        if (mode == "over") != (usd >= 50):
            continue
        level, ev, tag = era(title, brand)
        s = sorted({c for g in sites[iid] for c in GROUPS[g]}, key=lambda c: NAMES[c])
        flags = []
        if re.search(r"bootleg", title, re.I):
            flags.append("bootleg")
        if re.search(r"concert|tour", title, re.I):
            flags.append("tour / concert")
        if TAG_GONE.search(title):
            flags.append("tag gone")
        au = "com.au" in sites[iid]
        out.append({"title": title, "brand": brand, "size": x["size"], "condition": x["condition"], "usd": usd,
                    "local": f"{x['price']:g} {x['currency']}", "band": bands, "level": level, "ev": ev, "tag": tag,
                    "flags": flags, "kind": next(k for k, p in KIND if re.search(p, title, re.I)), "image": x["image"],
                    "ship": "au" if au else "eu", "countries": [NAMES[c] for c in s],
                    "url": f"https://www.vinted.{sorted(sites[iid])[0]}{x['path']}"})
    # Shops list the same new print many times (often in several languages): several near-identical titles at the
    # same price and brand are not one-off vintage pieces, so a "90s" in those titles doesn't count.
    common = {"red", "hot", "chili", "chilli", "peppers", "pepper", "rhcp", "soundgarden", "smashing", "pumpkins", "dinosaur",
              "the", "shirt", "tshirt", "tee", "size", "camiseta", "koszulka", "maglia", "felpa", "hoodie", "band"}
    words = [set(re.findall(r"[a-zà-ž]{3,}", r["title"].lower())) - common for r in out]
    for i, r in enumerate(out):
        twins = sum(1 for j, o in enumerate(out) if j != i and o["usd"] == r["usd"] and o["brand"] == r["brand"]
                    and len(words[i] & words[j]) >= 0.5 * len(words[i] | words[j]))
        if twins >= 2 and len(words[i]) >= 3:
            r["flags"].append("several copies listed")
            if r["level"] in ("strong", "possible") and not r["tag"] and not set(r["ev"]) - {"90s", "says 90s", "80s", "original"}:
                r["level"] = "none"
    rank = {"strong": 0, "possible": 1, "none": 2, "modern": 3}
    out.sort(key=lambda r: (rank[r["level"]], -r["usd"]))
    return out


def main(mode="over"):
    data = rows(mode)
    OUT.mkdir(parents=True, exist_ok=True)
    build_sprites(data, OUT / "photos", prefix=mode)
    for r in data:
        r.pop("image")
    page = Path(__file__).with_name("vinted_bands.html").read_text()
    page = page.replace("__TITLE__", "Vinted Bands $50+" if mode == "over" else "Vinted Bands Under $50").replace("__MODE__", mode).replace("__DATA__", json.dumps(data).replace("</", "<\\/"))
    (OUT / f"{mode}.html").write_text(page)
    return data


if __name__ == "__main__":
    from collections import Counter
    m = sys.argv[1] if len(sys.argv) > 1 else "over"
    d = rows(m) if "--dry" in sys.argv else main(m)
    print(len(d), Counter(b for r in d for b in r["band"]), Counter(r["level"] for r in d), Counter(r["kind"] for r in d),
          sum(1 for r in d if r.get("sprite")), "with photos")

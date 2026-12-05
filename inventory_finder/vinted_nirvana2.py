"""Nirvana / Kurt Cobain clothing on the 25 non-US/UK Vinted sites, $50+ or under $50, with photos and a 90s label.

Same idea as the first Nirvana list (vinted_nirvana.py: same filters, same simple page) with a fresh crawl that also
searches "kurt cobain", plus the 90s label from the later work (vinted_bands.era: title and tag brand only).

Usage: python -m inventory_finder.vinted_nirvana2 [over|under]
Input: data/vinted/nirv50/ or data/vinted/nirvU50/ (saved search pages). Output: output/vinted_nirvana/<mode>.html.
"""
import glob
import json
import re
import sys
import urllib.parse
from collections import defaultdict
from pathlib import Path

from .sprites import build as build_sprites
from .vinted_bands import NOT_APPAREL, TAG_GONE, era
from .vinted_nirvana import BAD_BRAND, BAD_WORD, BAND, GROUPS, KIND, NAMES, OTHER_BAND, OWN, RATE
from .vinted_parse import parse

OUT = Path("output/vinted_nirvana")
# keyword searches that point at a 90s piece (under $50 only; Vinted matches these loosely, so a hit is a lead, not proof)
SPEC = re.compile(r"^(single stitch|giant|brockum|screen stars|winterland|made in usa|euro tag|tag removed|tagless|199[0-4]|"
                  r"memorial|sub pop|90s|1990s|bootleg)$")
MEMORIAL = re.compile(r"memorial|1967\s*-\s*1994|r\.?i\.?p\b|rest in peace|\b1994\b", re.I)


def load(mode):
    items, sites, found = {}, defaultdict(set), defaultdict(set)
    for f in glob.glob(f"data/vinted/{'nirv50' if mode == 'over' else 'nirvU50'}/*.json"):
        for r in json.load(open(f)).get("results", []):
            site = re.search(r"vinted\.([a-z.]+)/", r["url"]).group(1)
            if site not in GROUPS:
                continue
            q = urllib.parse.parse_qs(urllib.parse.urlparse(r["url"]).query).get("search_text", [""])[0]
            kw = re.sub(r"^(nirvana|kurt cobain)\s*", "", q)
            for iid, it in parse(r["text"], site).items():
                sites[iid].add(site)
                items.setdefault(iid, it)
                if kw:
                    found[iid].add(kw)
    return items, sites, found


def label(title, brand):
    """vinted_bands.era plus the Nirvana rules: Tultex and 'Live 93' are modern, 1994 / memorial is a 90s clue."""
    if re.match(r"tultex|gildan|supreme|uniqlo|the roxx", brand or "", re.I) or re.search(r"live ?['’]?93", title, re.I):
        return "modern", [], ""
    level, ev, tag = era(title, brand)
    if level != "modern" and MEMORIAL.search(title):
        ev = ev + ["1994 / memorial"]
        vint = re.search(r"vintage|vtg|\bold\b", title, re.I)
        level = "strong" if vint or level == "strong" else "possible"
    return level, ev, tag


def rows(mode):
    items, sites, found = load(mode)
    out = []
    for iid, x in items.items():
        title, brand = x["title"], x["brand"]
        t = f"{title} {brand}"
        if not x["price"] or not re.search(r"nirvana|cobain", t, re.I):
            continue
        if BAD_BRAND.search(brand) or BAD_WORD.search(title) or NOT_APPAREL.search(title) or not BAND.search(t):
            continue
        if OTHER_BAND.search(title) and not OWN.search(title) and not title.lower().startswith("nirvana"):
            continue   # keyword-stuffed listing for another band
        if re.search(r"jacke|bomber|sweatpants?|joggers?|ticket|tickets|hemd", title, re.I):
            continue   # jackets / trousers / tickets (the first list also left jackets out: "Nirvana" is a model name)
        if re.search(r"sweater|knit|cardigan|flannel|mohair|jumper|glasses|sunglasses", title, re.I) and not re.search(r"nirvana", title, re.I):
            continue   # "Kurt Cobain style" knitwear / glasses, not band merch
        usd = round(x["price"] / RATE[x["currency"]])
        if (mode == "over") != (usd >= 50):
            continue
        level, ev, tag = label(title, brand)
        notes = ev + ([f"{tag} tag"] if tag and f"{tag} tag".lower() not in " ".join(ev).lower() else [])
        if re.search(r"bootleg", title, re.I) and "bootleg" not in notes:
            notes.append("bootleg")
        if re.search(r"concert|tour", title, re.I):
            notes.append("tour / concert")
        if TAG_GONE.search(title):
            notes.append("tag removed")
        s = sorted({c for g in sites[iid] for c in GROUPS[g]}, key=lambda c: NAMES[c])
        out.append({"title": title, "brand": brand, "size": x["size"], "condition": x["condition"], "usd": usd,
                    "local": f"{x['price']:g} {x['currency']}", "kind": next(k for k, p in KIND if re.search(p, title, re.I)),
                    "level": level, "notes": notes, "found": sorted(found[iid]), "image": x["image"], "countries": [NAMES[c] for c in s],
                    "url": f"https://www.vinted.{sorted(sites[iid])[0]}{x['path']}"})
    # the same new print listed many times by a shop: its "90s" wording doesn't count
    common = {"nirvana", "kurt", "cobain", "the", "shirt", "tshirt", "tee", "size", "camiseta", "koszulka", "maglia",
              "felpa", "hoodie", "band", "vintage", "rock", "grunge"}
    words = [set(re.findall(r"[a-zà-ž]{3,}", r["title"].lower())) - common for r in out]
    by_price = defaultdict(list)
    for i, r in enumerate(out):
        by_price[(r["usd"], r["brand"])].append(i)
    for i, r in enumerate(out):
        twins = sum(1 for j in by_price[(r["usd"], r["brand"])] if j != i and len(words[i] & words[j]) >= 0.5 * len(words[i] | words[j]))
        if twins >= 2 and len(words[i]) >= 3:
            r["notes"].append("several copies listed")
            if r["level"] in ("strong", "possible") and not any("tag" in n or n in ("single stitch", "made in USA") for n in r["notes"]):
                r["level"] = "none"
    if mode in ("under", "passed"):
        # under $50 the plain search is thousands of listings: keep only those with a 90s sign in the title / tag, plus
        # ones a 90s keyword search turned up although the title doesn't say (the word may be in the description)
        keep = []
        for r in out:
            hits = [k for k in r["found"] if SPEC.match(k)]
            if r["level"] in ("strong", "possible"):
                keep.append(r)
            elif r["level"] == "none" and hits and not re.search(r"\b(new|neu|neues|neuf|nuevo|nueva|nowa|nowy|nuovo)\b", r["title"], re.I) \
                    and not re.search(r"h&m|\bhm\b|divided|replay|zara|bershka|pull ?& ?bear|primark|stradivarius|shein|\b20[0-2]\ds?\b",
                                      f'{r["title"]} {r["brand"]}', re.I):
                r["level"] = "search"
                r["notes"].insert(0, "came up searching " + ", ".join(f'"{k}"' for k in hits))
                keep.append(r)
        out = keep if mode == "under" else [r for r in out if r not in keep]   # "passed": the rest of the under-$50 listings
    for r in out:
        r.pop("found")
    out.sort(key=lambda r: -r["usd"])
    return out


def main(mode="over"):
    data = rows(mode)
    OUT.mkdir(parents=True, exist_ok=True)
    build_sprites(data, OUT / "photos", prefix=mode)
    data = [r for r in data if r.get("sprite")] + [r for r in data if not r.get("sprite")]
    for r in data:
        r.pop("image")
    page = Path(__file__).with_name("vinted_nirvana2.html").read_text()
    page = page.replace("__TITLE__", "Vinted Nirvana $50+" if mode == "over" else "Vinted Nirvana Under $50")
    page = page.replace("__MODE__", mode).replace("__DATA__", json.dumps(data).replace("</", "<\\/"))
    (OUT / f"{mode}.html").write_text(page)
    return data


if __name__ == "__main__":
    from collections import Counter
    m = sys.argv[1] if len(sys.argv) > 1 else "over"
    d = rows(m) if "--dry" in sys.argv else main(m)
    print(len(d), Counter(r["level"] for r in d), Counter(r["kind"] for r in d), sum(1 for r in d if r.get("sprite")), "with photos")

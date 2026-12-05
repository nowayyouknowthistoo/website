"""The $50+ shirts and tops the Vinted Nirvana and band searches turned up but the $50+ lists left out (another band,
a movie or sports tee, a brand the filters dropped, no band name in the title). Same saved crawls of the 25 Vinted
country sites (data/vinted/nirv50, data/vinted/bands50); nothing new is fetched. Jewellery, bags, shoes, coats,
trousers, knitwear and button shirts are still dropped.

Usage: python -m inventory_finder.vinted_over50_passed [over|under]
Output: output/vinted_over50_passed/index.html + photos/.
"""
import json
import re
from pathlib import Path

from . import vinted_bands as B
from . import vinted_nirvana2 as N
from .sprites import build as build_sprites
from .vinted_bands import KIND, NOT_APPAREL, TAG_GONE, era

OUT = Path("output/vinted_over50_passed")
TOP = re.compile(r"t-?shirts?|\btees?\b|shirt|long ?sleeve|longsleeve|hoodie|sweat|crewneck|jersey|tank|tričko|tricko|"
                 r"koszulka|camiseta|camisola|t-paita|trøje|maglietta|maglia|bluza|felpa|sudadera|mikina|tröja|langarm|"
                 r"manches|\bcap\b|snapback|\bhat\b|beanie|top\b|polo|ringer", re.I)
NOT_TOP = re.compile(r"koszula|button ?up|button ?down|chemise|camicia|hemd|flannel|blazer|jumper|sweter|sweater|knit|"
                     r"cardigan|alpaca|mohair|wool|šaty|dress", re.I)
KINDS = ["tee", "long sleeve", "hoodie / sweat", "jersey", "hat"]


def item_id(url):
    return url.split("/items/")[1].split("-")[0]


def rows(mode="over"):
    """over: $50+ from the Nirvana and band searches. under: below $50 from the band searches (the Nirvana under-$50
    leftovers have their own page, vinted_nirvana_passed)."""
    if mode == "over":
        kept = {item_id(r["url"]) for r in N.rows("over")} | {item_id(r["url"]) for r in B.rows("over")}
        sources = (("Nirvana / Kurt Cobain", N.load("over")[:2]), ("RHCP / Soundgarden / Pumpkins / Dinosaur Jr", B.load("over")))
    else:
        kept = {item_id(r["url"]) for r in B.rows("under")}
        sources = (("RHCP / Soundgarden / Pumpkins / Dinosaur Jr", B.load("under")),)
    out, seen = [], set()
    for search, (items, sites) in sources:
        for iid, x in items.items():
            title, brand = x["title"], x["brand"]
            if str(iid) in kept or iid in seen or not x["price"] or x["currency"] not in N.RATE:
                continue
            usd = round(x["price"] / N.RATE[x["currency"]])
            if (usd >= 50) != (mode == "over") or not TOP.search(title) or NOT_TOP.search(title) or NOT_APPAREL.search(title) \
                    or N.BAD_WORD.search(title) or N.BAD_BRAND.search(brand):
                continue
            seen.add(iid)
            level, ev, tag = era(title, brand)
            notes = ev + ([f"{tag} tag"] if tag and f"{tag} tag".lower() not in " ".join(ev).lower() else [])
            if re.search(r"bootleg", title, re.I) and "bootleg" not in notes:
                notes.append("bootleg")
            if re.search(r"concert|tour", title, re.I):
                notes.append("tour / concert")
            if TAG_GONE.search(title):
                notes.append("tag removed")
            s = sorted(sites[iid], key=lambda g: list(N.GROUPS).index(g))
            countries = sorted({c for g in s for c in N.GROUPS[g]}, key=lambda c: N.NAMES[c])
            ship = "Australia: can ship to a UK address" if s[0] == "com.au" else "EU: ships within the EU"
            kind = next(k for k, p in KIND if re.search(p, title, re.I))
            out.append({"title": title, "brand": brand, "size": x["size"], "condition": x["condition"], "usd": usd,
                        "local": f"{x['price']:g} {x['currency']}", "kind": "hoodie / sweat" if kind == "jacket" else kind,
                        "level": level, "notes": notes, "image": x["image"],
                        "where": f"{ship} · came up in the {search} search · Seen in {', '.join(N.NAMES[c] for c in countries)}",
                        "url": f"https://www.vinted.{s[0]}{x['path']}"})
    out.sort(key=lambda r: -r["usd"])
    return out


SUB = ("The $50+ shirts and tops that the Vinted searches for Nirvana / Kurt Cobain, Red Hot Chili Peppers, Soundgarden, "
       "Smashing Pumpkins and Dinosaur Jr turned up but the $50+ lists left out: other bands' and movie tees that sellers "
       "tag with those names, brands the filters dropped, and listings with no band name in the title. Same crawl of the "
       "25 EU and Australian Vinted sites, Dec 5, 2026. Jewellery, bags, shoes, coats, trousers, knitwear and button "
       "shirts are still left out. The line under each listing gives any 90s sign in the title or tag: <b style=\"color:"
       "var(--strong)\">strong</b> (vintage 90s, single stitch, Giant / Brockum / Screen Stars / Winterland tag, made in "
       "USA), <b style=\"color:var(--maybe)\">possible</b> (a 199x date, bootleg wording), or <i>looks modern</i>. Prices "
       "are the seller's price before Vinted's buyer fee, in USD. Tap a photo to open the listing.")


SUB_UNDER = ("The shirts and tops under $50 that the Vinted searches for Red Hot Chili Peppers, Soundgarden, Smashing "
             "Pumpkins and Dinosaur Jr turned up but the under-$50 band list left out: other bands' and movie tees that "
             "sellers tag with those names, and listings with no band name in the title. Same crawl of the 25 EU and "
             "Australian Vinted sites, Dec 5, 2026. Jewellery, bags, shoes, coats, trousers, knitwear and button shirts are "
             "still left out." + SUB[SUB.index(" The line under"):])


def main(mode="over"):
    data = rows(mode)
    out = OUT if mode == "over" else Path("output/vinted_bands_under_passed")
    out.mkdir(parents=True, exist_ok=True)
    build_sprites(data, out / "photos", prefix="op" if mode == "over" else "bp")
    data = [r for r in data if r.get("sprite")] + [r for r in data if not r.get("sprite")]
    for r in data:
        r.pop("image", None)
    page = Path(__file__).with_name("list_page.html").read_text()
    head = (f"$50+ on Vinted: the {len(data)} shirts left off the band lists" if mode == "over"
            else f"Under $50 on Vinted: the {len(data)} shirts left off the band list")
    page = (page.replace("__TITLE__", "Vinted $50+ Passed" if mode == "over" else "Vinted Bands Under $50 Passed")
            .replace("__HEAD__", json.dumps(head)).replace("__SUB__", json.dumps(SUB if mode == "over" else SUB_UNDER)).replace("__KINDS__", json.dumps(["all", *KINDS]))
            .replace("__DATA__", json.dumps(data).replace("</", "<\\/")))
    (out / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    from collections import Counter
    import sys
    d = main(sys.argv[1] if len(sys.argv) > 1 else "over")
    print(len(d), Counter(r["kind"] for r in d), Counter(r["level"] for r in d), sum(1 for r in d if r.get("sprite")), "with photos")

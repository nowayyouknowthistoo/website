"""Nirvana / Kurt Cobain clothing on Depop US, with photos and a 90s label.

Depop shows 24 listings per search with no next page, so the crawl read the plain "nirvana" and "kurt cobain" searches
split into price bands, plus 90s keyword searches (single stitch, Giant, Brockum, bootleg, 1991-1994, ...) per price
band. Each search returns its 24 best matches, so this is a deep sample, not every Nirvana listing on Depop.
Search cards have no title: the listing link's slug (the first words of the description) stands in for it.

Usage: python -m inventory_finder.depop_nirvana [--dry]
Input: data/depop/*.json (saved search pages). Output: output/depop_nirvana/index.html + photos/.
"""
import glob
import json
import re
import sys
from pathlib import Path

from .depop_finds import BANDS, MODERN, MODERN_BRANDS, NOT_THE_BAND
from .depop_parse import cards
from .sprites import build as build_sprites

OUT = Path("output/depop_nirvana")
NIRVANA = re.compile(BANDS["Nirvana"])
NOT_APPAREL = re.compile(r"\bcd\b|-cd-|vinyl|cassette|poster|keychain|patch|magazine|\blp\b|-lp-|framed|ornament|-pin-|"
                         r"sticker|book|guitar|mug|blanket|tapestry|flag|figure|funko|lighter|necklace|ring|earring|"
                         r"phone|case|skirt|jeans|pants|shorts|shoes|converse|socks|bag|tote|cardigan|sweater|knit|"
                         r"flannel|corset|dress|bikini|-tank-top-|lanyard|card|print-only|photo")
STRONG = [(r"single-?stitch|single-stich", "single stitch"), (r"made-in-usa|made-in-the-usa", "made in USA"),
          (r"(vintage|vtg|true-vintage).*(90s|1990s|80s|-9[1-4]-|199[0-4])|(90s|1990s|199[0-4]).*(vintage|vtg)", "vintage 90s")]
POSSIBLE = [(r"199[0-9]|-9[1-4]-|90s|1990s", "dated 90s"), (r"bootleg|parking-lot", "bootleg"),
            (r"memorial|1967-1994|rip-kurt", "1994 / memorial"), (r"grail|deadstock|authentic|original", "claims original")]
OLD_TAGS = {"Giant": "strong", "Brockum": "strong", "Screen Stars": "strong", "Oneita": "strong", "Winterland": "strong",
            "Anvil": "possible", "Fruit of the Loom": "possible", "Hanes": "possible", "Murina": "possible"}
KINDS = [("hat", r"\bhat\b|\bcap\b|beanie|snapback"), ("hoodie / sweat", r"hoodie|sweatshirt|sweater|crewneck|jumper"),
         ("long sleeve", r"long[- ]sleeve"), ("tee", r"")]


def load():
    out = {}
    for f in glob.glob("data/depop/*.json"):
        d = json.load(open(f))
        if not isinstance(d, dict):
            continue
        for r in d.get("results", []):
            if "depop.com/search/" not in r["url"]:
                continue
            q = re.search(r"q=([^&]+)", r["url"]).group(1).replace("%20", " ").replace("+", " ").lower()
            if not re.search(r"nirvan|kurt|cobain|kobain", q):
                continue
            for c in cards(r.get("text") or ""):
                c["query"] = q
                out.setdefault(c["url"], c)
    return out


def rows():
    out = []
    for c in load().values():
        slug = c["slug"]
        words = slug.split("-")[1:-1]          # drop seller handle and the hash suffix
        title = " ".join(words)
        s = "-" + "-".join(words) + "-"
        if not c["price"] or not NIRVANA.search(s) or re.search(NOT_THE_BAND, s) or NOT_APPAREL.search(s):
            continue
        brand = c["text"][0] if c["text"] else ""
        size = c["text"][1] if len(c["text"]) > 1 else ""
        notes = [n for p, n in STRONG if re.search(p, s)]
        level = "strong" if notes else "none"
        if OLD_TAGS.get(brand):
            notes.append(f"{brand} tag")
            if OLD_TAGS[brand] == "strong":
                level = "strong"
        for p, n in POSSIBLE:
            if re.search(p, s) and n not in notes and not (n == "dated 90s" and "vintage 90s" in notes):
                notes.append(n)
                if level == "none":
                    level = "possible"
        if level == "none" and OLD_TAGS.get(brand) == "possible" and re.search(r"vintage|vtg", s):
            level = "possible"
        if re.search(MODERN, s) or brand in MODERN_BRANDS or brand in ("Tultex", "Gildan", "Supreme", "Uniqlo"):
            level = "modern"
        alt = c["alt"].lower()
        out.append({"title": title, "brand": brand, "size": size, "condition": "",
                    "usd": round(c["price"]), "local": f"was ${c['orig']:g}" if c["orig"] else "",
                    "kind": next(k for k, p in KINDS if re.search(p, alt + " " + title)), "level": level, "notes": notes,
                    "image": c["image"], "where": "Depop US · ships within the US", "url": c["url"]})
    out.sort(key=lambda r: -r["usd"])
    return out


SUB = ("Nirvana and Kurt Cobain clothing on Depop US, read Dec 5, 2026. Depop shows only 24 listings per search and "
       "no next page, so this is a deep sample rather than every listing: the plain \"nirvana\" and \"kurt cobain\" "
       "searches split into 19 price bands, plus 90s keyword searches (single stitch, vintage 90s, Giant, Brockum, "
       "bootleg, 1991–1994, Screen Stars, Sub Pop, kurt cobain vintage) in 6 price bands each. Search results don't show "
       "a title, so the text shown is the start of the listing's description. Prices are the seller's asking price in USD "
       "before Depop's fees and shipping. The line under each listing: <b style=\"color:var(--strong)\">strong</b> "
       "(single stitch, made in USA, vintage + a 90s date, or a Giant / Brockum / Screen Stars / Oneita / Winterland tag), "
       "<b style=\"color:var(--maybe)\">possible</b> (a 90s date, bootleg, memorial, \"original\", or an old tag with "
       "\"vintage\"), or <i>looks modern</i> (reprint, inspired, y2k, H&amp;M, Hot Topic, Tultex, Gildan). Sellers often "
       "write \"vintage\" on new prints, so check the photos and description. Tap a photo to open the listing.")


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    build_sprites(data, OUT / "photos", prefix="depop")
    data = [r for r in data if r.get("sprite")] + [r for r in data if not r.get("sprite")]
    for r in data:
        r.pop("image")
    page = Path(__file__).with_name("list_page.html").read_text()
    page = (page.replace("__TITLE__", "Depop Nirvana US").replace("__HEAD__", json.dumps("Nirvana on Depop US"))
            .replace("__SUB__", json.dumps(SUB)).replace("__KINDS__", json.dumps(["all", "tee", "long sleeve", "hoodie / sweat", "hat"]))
            .replace("__DATA__", json.dumps(data).replace("</", "<\\/")))
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    from collections import Counter
    d = rows() if "--dry" in sys.argv else main()
    print(len(d), Counter(r["level"] for r in d), Counter(r["kind"] for r in d), sum(1 for r in d if r.get("sprite")), "with photos")

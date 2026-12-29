"""Patagonia Synchilla (Snap-T pullovers/jackets, Synchilla fleece), men's size L or XL, across every
US-shipping app I can read: Depop US, Vinted US, Mercari US, Poshmark US. (eBay blocks automated reads.)

Tabs = app. Menu = size (Large / XL). Kept only if it's Synchilla / Snap-T and size L or XL.
Nothing dropped for looking modern or reprinted — you decide.
Usage: python -m inventory_finder.patagonia_synchilla
"""
import glob, json, re
from collections import Counter
from pathlib import Path
from . import bands_all_page as A
from . import gd_allapps as GD
from . import sprites

OUT = Path("output/patagonia_synchilla")

SYN = re.compile(r"synchilla|snap[\s-]?t\b|snap[\s-]?t pullover|snap tee", re.I)
# must also clearly be Patagonia (snap-t searches can surface dupes of other brands' "snap tee")
PATA = re.compile(r"patagonia|synchilla", re.I)
XL = re.compile(r"\bxl\b|\bx-?large\b|extra ?large|\bxxl\b", re.I)
L = re.compile(r"\blarge\b|\bl\b|\bl/xl\b", re.I)
WOMENS = re.compile(r"\bwomen'?s?\b|\bwmns?\b|\bwomans?\b|\bladies\b|\bgirls?\b", re.I)


def size_bucket(text, size):
    s = f"{size} {text}"
    if XL.search(s):
        return "XL"
    if L.search(s):
        return "L"
    return None


def rows():
    out, seen = [], set()
    srcs = [
        (A.depop, sorted(glob.glob("data/crawl_patagonia_depop/*.txt"))),
        (A.vinted, sorted(glob.glob("data/crawl_patagonia_vinted/*.txt"))),
        (A.poshmark, sorted(glob.glob("data/crawl_patagonia_posh/*.txt"))),
        (GD.mercari, sorted(glob.glob("data/crawl_patagonia_mercari/*.txt"))),
    ]
    for gen, files in srcs:
        for r in gen(files):
            text = f"{r['title']} {r.get('alt','')} {r.get('brand','')}"
            size = r.get("size", "") or ""
            if r["url"] in seen or not SYN.search(text) or not PATA.search(text):
                continue
            # drop clearly women's-only listings (keep unisex / unspecified)
            if WOMENS.search(text) and not re.search(r"\bmen'?s?\b|unisex", text, re.I):
                continue
            bucket = size_bucket(text, size)
            if not bucket:
                continue
            seen.add(r["url"])
            src = r.get("src", "")
            app = ("Depop US" if "Depop" in src else "Vinted US" if "Vinted" in src
                   else "Mercari US" if "Mercari" in src else "Poshmark US")
            out.append({k: v for k, v in r.items() if k != "alt"} |
                       {"kind": app, "level": bucket,
                        "notes": [x for x in [size, app] if x]})
    order = {"L": 0, "XL": 1}
    out.sort(key=lambda r: (order[r["level"]], -r["usd"]))
    return out


SUB = ("<b>Patagonia Synchilla</b> — Snap-T pullovers and jackets and Synchilla fleece — in men's <b>Large</b> "
       "or <b>XL</b>, from Depop US, Vinted US, Mercari US and Poshmark US. Read Dec 29, 2026. Tabs are the "
       "<b>app</b>; the menu is the <b>size</b> (Large / XL). Clearly women's-only listings are left out; "
       "unisex kept. Nothing removed for looking modern or reprinted — you decide. Prices are the seller's USD "
       "price before fees. eBay isn't here: it blocks automated reads. Tap a photo to open the listing.")


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uniq = [dict(r) for r in {r["url"]: r for r in data}.values()]
    sprites.build(uniq, OUT / "photos", prefix="ps")
    sp = {r["url"]: r["sprite"] for r in uniq if r.get("sprite")}
    for r in data:
        r.pop("image", None)
        if r["url"] in sp:
            r["sprite"] = sp[r["url"]]
    data = [r for r in data if r.get("sprite")]
    front = ["Depop US", "Vinted US", "Mercari US", "Poshmark US"]
    counts = Counter(r["kind"] for r in data)
    kinds = [k for k in front if k in counts]
    page = Path("inventory_finder/list_page_eras.html").read_text()
    page = re.sub(r'const ERAS=\[.*?\];',
                  'const ERAS=[["all","Any size"],["L","Large"],["XL","XL"]];', page, count=1)
    page = re.sub(r'const L=\{.*?\}\[r\.level\];',
                  'const L={"L":["Large","strong"],"XL":["XL","strong"]}[r.level];', page, count=1)
    page = (page.replace("__TITLE__", "Patagonia Synchilla — men's L/XL")
            .replace("__HEAD__", json.dumps("Patagonia Synchilla · men's L / XL · Depop · Vinted · Mercari · Poshmark (US)"))
            .replace("__SUB__", json.dumps(SUB))
            .replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", '</title><meta name="claude:search" content="Patagonia Synchilla Snap-T '
                        'fleece pullover mens large XL Depop Vinted Mercari Poshmark US">', 1)
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    d = main()
    print("TOTAL", len({r["url"] for r in d}))
    print("app:", Counter(r["kind"] for r in d).most_common())
    print("size:", Counter(r["level"] for r in d).most_common())

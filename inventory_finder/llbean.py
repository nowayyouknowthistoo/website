"""L.L. Bean vintage T-shirts and long-sleeves across the four US-shipping apps (Depop, Vinted,
Mercari, Poshmark). Includes the bright multi-color "jellybean" graphics collectors chase.

NOTE: bare "jellybean" turned out to be an unrelated kids' clothing brand (plus Jellycat / Jelly
Belly noise), NOT a vintage label — so this page is L.L. Bean only, and "jellybean" is treated as
a color-style for the bright/rainbow L.L. Bean tees (its own tab).
Usage: python -m inventory_finder.llbean
"""
import glob, json, re
from collections import Counter
from pathlib import Path
from . import bands_all_page as A
from . import gd_allapps as GD
from . import sprites

OUT = Path("output/llbean")
LLB = re.compile(r"l\.?l\.?\s?bean", re.I)
TOP = re.compile(r"shirt|tee|\bt-?shirt\b|long ?sleeve|longsleeve|\btank\b|henley", re.I)
NOT_TOP = re.compile(r"\bjacket\b|fleece|\bvest\b|\bpants\b|short|\bhat\b|cap|beanie|\bbag\b|tote|"
                     r"backpack|\bboot\b|\bshoe\b|slipper|sweater|sweatshirt|hoodie|parka|flannel|"
                     r"blanket|mitten|glove|\bsock\b|\bscarf\b|wallet|duffle|duffel", re.I)

NINETIES = re.compile(r"\b199\d\b|single ?stitch|\b90s\b|\b90['\u2019]s\b|made in usa|\busa made\b", re.I)
VINTAGEISH = re.compile(r"vintage|retro|\bvtg\b|deadstock|\bog\b", re.I)

FISH = re.compile(r"\bfish|trout|bass|salmon|marlin|lobster|crab|nautical|\bsea\b|sail|canoe|kayak|"
                  r"\bduck\b|loon|angler|fly ?fish", re.I)
WILD = re.compile(r"\bbear\b|moose|\bdeer\b|\belk\b|\bbird\b|eagle|\bwolf\b|\bfox\b|butterfly|frog|"
                  r"wildlife|animal|\bowl\b|turtle|heron|\bduck\b", re.I)
SCENIC = re.compile(r"mountain|forest|\btree\b|nature|\bmaine\b|national ?park|scenic|\blake\b|river|"
                    r"\bcamp|\bhik|trail|\bleaf\b|\bpine\b|outdoor|wilderness", re.I)
COLOR = re.compile(r"jelly ?bean|rainbow|multi[\s-]?colou?r|colou?r ?block|\bbright\b|neon", re.I)


def era(text):
    if NINETIES.search(text):
        return "90s"
    if VINTAGEISH.search(text):
        return "possible"
    return "unsure"


def kind_of(text):
    if COLOR.search(text):
        return "Colorful / jellybean"
    if FISH.search(text):
        return "Fish / marine"
    if WILD.search(text):
        return "Wildlife / animals"
    if SCENIC.search(text):
        return "Nature / scenic"
    return "Other L.L. Bean"


def rows():
    out, seen = [], set()
    srcs = [
        (A.depop, sorted(glob.glob("data/crawl_llbean_depop/*.txt"))),
        (A.vinted, sorted(glob.glob("data/crawl_llbean_vinted/*.txt"))),
        (A.poshmark, sorted(glob.glob("data/crawl_llbean_posh/*.txt"))),
        (GD.mercari, sorted(glob.glob("data/crawl_llbean_mercari/*.txt"))),
    ]
    for gen, files in srcs:
        for r in gen(files):
            text = f"{r['title']} {r.get('alt','')} {r.get('brand','')}"
            if r["url"] in seen or not LLB.search(text):
                continue
            if not TOP.search(text) or NOT_TOP.search(text):
                continue
            seen.add(r["url"])
            src = r.get("src", "")
            app = ("Depop US" if "Depop" in src else "Vinted US" if "Vinted" in src
                   else "Mercari US" if "Mercari" in src else "Poshmark US")
            out.append({k: v for k, v in r.items() if k != "alt"} |
                       {"kind": kind_of(text), "level": era(text), "app": app,
                        "notes": [x for x in [r.get("size"), app] if x]})
    order = {"90s": 0, "possible": 1, "unsure": 2}
    out.sort(key=lambda r: (order[r["level"]], -r["usd"]))
    return out


SUB = ("Vintage <b>L.L. Bean</b> <b>T-shirts and long-sleeves</b> from Depop US, Vinted US, Mercari US and "
       "Poshmark US. Read Dec 29, 2026. Tabs are the <b>graphic</b> — fish / marine, wildlife / animals, "
       "nature / scenic, or the bright multi-color <b>\u201cjellybean\u201d</b> ones — plus other. The menu is the "
       "<b>era</b>: 90s (a 199x date, single stitch, made in USA), possibly 90s (just says vintage), or undated. "
       "Tees and long-sleeves only; jackets, fleece, flannels, bags and boots left out. Heads-up: plain "
       "\u201cjellybean\u201d is a separate kids' label, so this page is L.L. Bean only and treats jellybean as a color "
       "style. Nothing removed for looking modern or reprinted \u2014 you decide. Tap a photo to open the listing.")


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uniq = [dict(r) for r in {r["url"]: r for r in data}.values()]
    sprites.build(uniq, OUT / "photos", prefix="lb")
    sp = {r["url"]: r["sprite"] for r in uniq if r.get("sprite")}
    for r in data:
        r.pop("image", None)
        if r["url"] in sp:
            r["sprite"] = sp[r["url"]]
    data = [r for r in data if r.get("sprite")]
    front = ["Colorful / jellybean", "Fish / marine", "Wildlife / animals", "Nature / scenic", "Other L.L. Bean"]
    counts = Counter(r["kind"] for r in data)
    kinds = [k for k in front if k in counts]
    page = Path("inventory_finder/list_page_eras.html").read_text()
    eras = '[["all","Any era"],["90s","90s (dated)"],["possible","Possibly 90s"],["unsure","Undated"]]'
    page = re.sub(r'const ERAS=\[.*?\];', f'const ERAS={eras};', page, count=1)
    page = re.sub(r'const L=\{.*?\}\[r\.level\];',
                  'const L={"90s":["90s","strong"],"possible":["possibly 90s","maybe"],'
                  '"unsure":["undated","search"]}[r.level];', page, count=1)
    page = (page.replace("__TITLE__", "L.L. Bean vintage tees & long-sleeves")
            .replace("__HEAD__", json.dumps("Vintage L.L. Bean · tees &amp; long-sleeves · Depop · Vinted · Mercari · Poshmark (US)"))
            .replace("__SUB__", json.dumps(SUB))
            .replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", '</title><meta name="claude:search" content="vintage L.L. Bean jellybean '
                        'colorful nature fish wildlife 90s t-shirts long sleeves Depop Vinted Mercari Poshmark US">', 1)
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    d = main()
    print("TOTAL", len({r["url"] for r in d}))
    print("app:", Counter(r["app"] for r in d).most_common())
    print("type:", Counter(r["kind"] for r in d).most_common())
    print("era:", Counter(r["level"] for r in d).most_common())

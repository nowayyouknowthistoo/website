"""Vintage REI (the outdoor co-op) T-shirts and long-sleeves across every US-shipping app I can read:
Depop US, Vinted US, Mercari US, Poshmark US. Biased to the 90s but keeps undated — you decide.

Tabs = type (Nature / outdoor graphic, Co-op / logo text, Other). Menu = era (90s / possibly 90s /
undated). Tees and long-sleeves only (REI's jackets, fleece, gear, bags, hats left out).
Usage: python -m inventory_finder.rei_hi
"""
import glob, html, json, re
from collections import Counter
from pathlib import Path
from . import bands_all_page as A
from . import gd_allapps as GD
from . import sprites

OUT = Path("output/rei_hi")

# REI the brand: the token "rei" (not inside another word) or an REI-co-op spell-out.
REI = re.compile(r"\brei\b|\br\.e\.i\b|co[\s-]?op|recreational equipment", re.I)
REI_NO = re.compile(r"rei ?ayanami|rei ?todoroki|evangelion|rei ?kawakubo|comme des|street fighter|"
                    r"\brei do\b|madrid|\brei a\b", re.I)
# must be a tee or long-sleeve (keep REI's shirts, drop its gear/outerwear)
TOP = re.compile(r"shirt|tee|\bt-?shirt\b|long ?sleeve|longsleeve|henley|thermal|crew ?neck|\btank\b", re.I)
NOT_TOP = re.compile(r"\bjacket\b|fleece|\bvest\b|\bpants\b|\bshorts\b|\bhat\b|\bcap\b|beanie|\bbag\b|"
                     r"backpack|sleeping|\btent\b|glove|\bsock\b|\bboot\b|\bshoe\b|pullover jacket|"
                     r"windbreaker|parka|\bbib\b|gaiter|\bbelt\b|water bottle|trekking|"
                     r"sweater|sweatshirt|cardigan|hoodie|hooded", re.I)

NINETIES = re.compile(r"\b199\d\b|single ?stitch|\b90s\b|\b90['\u2019]s\b|ninet|made in usa|\busa made\b", re.I)
VINTAGEISH = re.compile(r"vintage|retro|\bog\b|\bvtg\b|deadstock|true vintage", re.I)

NATURE = re.compile(r"mountain|nature|outdoor|wildlife|\bbear\b|\bwolf\b|eagle|\bfish\b|\btree\b|forest|"
                    r"trail|hik|\bcamp|river|\bpeak\b|summit|scenic|landscape|canoe|kayak|climb|"
                    r"national ?park|\bbird\b|\bmoon\b|\bsun\b|\bearth\b|wilderness|cactus|desert|"
                    r"\bgraphic\b|\belk\b|\bdeer\b|\bhawk\b|\bwave\b|snow|alpine|ridge", re.I)
COOP = re.compile(r"co[\s-]?op|recreational equipment|spell ?out|logo|member", re.I)


def era(text):
    if NINETIES.search(text):
        return "90s"
    if VINTAGEISH.search(text):
        return "possible"
    return "unsure"


def kind_of(text):
    if NATURE.search(text):
        return "Nature / outdoor graphic"
    if COOP.search(text):
        return "Co-op / logo text"
    return "Other REI shirt"


def rows():
    out, seen = [], set()
    srcs = [
        (A.depop, sorted(glob.glob("data/crawl_rei_depop/*.txt"))),
        (A.vinted, sorted(glob.glob("data/crawl_rei_vinted/*.txt"))),
        (A.poshmark, sorted(glob.glob("data/crawl_rei_posh/*.txt"))),
        (GD.mercari, sorted(glob.glob("data/crawl_rei_mercari/*.txt"))),
    ]
    for gen, files in srcs:
        for r in gen(files):
            text = f"{r['title']} {r.get('alt','')} {r.get('brand','')}"
            if r["url"] in seen or not REI.search(text) or REI_NO.search(text):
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


SUB = ("Vintage <b>REI</b> (the outdoor co-op) <b>T-shirts and long-sleeves</b> from Depop US, Vinted US, "
       "Mercari US and Poshmark US. Read Dec 29, 2026. Tabs are the <b>type</b> — a nature / outdoor graphic, "
       "or a Co-op / logo spell-out, or other. The menu is the <b>era</b>: <b>90s</b> (a 199x date, single "
       "stitch, made in USA), <b>possibly 90s</b> (just says vintage / retro), or <b>undated</b>. Tees and "
       "long-sleeves only — REI's jackets, fleece, bags, hats and gear are left out. Nothing removed for "
       "looking modern or reprinted — you decide. Prices are the seller's USD price before fees. Tap a photo "
       "to open the listing.")


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uniq = [dict(r) for r in {r["url"]: r for r in data}.values()]
    sprites.build(uniq, OUT / "photos", prefix="re")
    sp = {r["url"]: r["sprite"] for r in uniq if r.get("sprite")}
    for r in data:
        r.pop("image", None)
        if r["url"] in sp:
            r["sprite"] = sp[r["url"]]
    data = [r for r in data if r.get("sprite")]
    front = ["Nature / outdoor graphic", "Co-op / logo text", "Other REI shirt"]
    counts = Counter(r["kind"] for r in data)
    kinds = [k for k in front if k in counts]
    page = Path("inventory_finder/list_page_eras.html").read_text()
    eras = '[["all","Any era"],["90s","90s (dated)"],["possible","Possibly 90s"],["unsure","Undated"]]'
    page = re.sub(r'const ERAS=\[.*?\];', f'const ERAS={eras};', page, count=1)
    page = re.sub(r'const L=\{.*?\}\[r\.level\];',
                  'const L={"90s":["90s","strong"],"possible":["possibly 90s","maybe"],'
                  '"unsure":["undated","search"]}[r.level];', page, count=1)
    page = (page.replace("__TITLE__", "Vintage REI tees & long-sleeves")
            .replace("__HEAD__", json.dumps("Vintage REI · tees &amp; long-sleeves · Depop · Vinted · Mercari · Poshmark (US)"))
            .replace("__SUB__", json.dumps(SUB))
            .replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", '</title><meta name="claude:search" content="vintage REI co-op outdoor '
                        'nature graphic 90s t-shirts long sleeves Depop Vinted Mercari Poshmark US">', 1)
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    d = main()
    print("TOTAL", len({r["url"] for r in d}))
    print("app:", Counter(r["app"] for r in d).most_common())
    print("type:", Counter(r["kind"] for r in d).most_common())
    print("era:", Counter(r["level"] for r in d).most_common())

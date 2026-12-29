"""Smashing Pumpkins shirts across every US-shipping app: Depop US, Vinted US, Mercari US, Poshmark US.
All prices. Tabs = album/type; menu = era (90s / 00s / undated). Nothing dropped for looking modern.
Usage: python -m inventory_finder.smashing_all
"""
import glob, json, re
from collections import Counter
from pathlib import Path
from . import bands_all_page as A
from . import gd_allapps as GD
from . import sprites

OUT = Path("output/smashing_all")
# require a real Smashing Pumpkins signal (avoid bare "zero"/"adore"/"1979" false hits)
KEEP = re.compile(r"smashing|pumpkins|corgan|mellon collie|siamese dream|machina", re.I)
NON_APPAREL = re.compile(r"\b(poster|vinyl|\blp\b|\bcd\b|cassette|ticket|stub|\bpin\b|button|magazine|"
                         r"book|funko|figure|\bmug\b|sticker|patch|\bphoto\b|postcard)\b", re.I)
APPAREL = re.compile(r"shirt|tee|\bt-?shirt\b|long ?sleeve|longsleeve|\btank\b|hoodie|sweat|crew", re.I)

KIND_RULES = [
    ("Mellon Collie", re.compile(r"mellon collie|bullet with butterfly|tonight tonight|\b1979\b", re.I)),
    ("Siamese Dream", re.compile(r"siamese dream|cherub|\btoday\b|\brocket\b", re.I)),
    ("Gish", re.compile(r"\bgish\b", re.I)),
    ("Adore", re.compile(r"\badore\b", re.I)),
    ("Zero / star logo", re.compile(r"\bzero\b|star logo|glow in the dark", re.I)),
    ("Bootleg / art", re.compile(r"bootleg|rap tee|single ?stitch|homemade", re.I)),
]


def era(text):
    if re.search(r"\b199\d\b|single ?stitch|made in usa|giant|brockum|winterland", text, re.I):
        return "90s"
    if re.search(r"\b200\d\b", text):
        return "00s"
    return "unsure"


def kind_of(text):
    for name, rx in KIND_RULES:
        if rx.search(text):
            return name
    return "Smashing Pumpkins (other)"


def rows():
    out, seen = [], set()
    srcs = [
        (A.depop, sorted(glob.glob("data/crawl_smashing_all_depop/*.txt"))),
        (A.vinted, sorted(glob.glob("data/crawl_smashing_all_vinted/*.txt"))),
        (A.poshmark, sorted(glob.glob("data/crawl_smashing_all_posh/*.txt"))),
        (GD.mercari, sorted(glob.glob("data/crawl_smashing_all_mercari/*.txt"))),
    ]
    for gen, files in srcs:
        for r in gen(files):
            text = f"{r['title']} {r.get('alt','')} {r.get('brand','')}"
            if r["url"] in seen or not KEEP.search(text):
                continue
            if NON_APPAREL.search(text) and not APPAREL.search(text):
                continue
            seen.add(r["url"])
            src = r.get("src", "")
            app = ("Depop US" if "Depop" in src else "Vinted US" if "Vinted" in src
                   else "Mercari US" if "Mercari" in src else "Poshmark US")
            out.append({k: v for k, v in r.items() if k != "alt"} |
                       {"kind": kind_of(text), "level": era(text), "app": app,
                        "notes": [x for x in [r.get("size"), app] if x]})
    order = {"90s": 0, "00s": 1, "unsure": 2}
    out.sort(key=lambda r: (order[r["level"]], -r["usd"]))
    return out


SUB = ("Smashing Pumpkins shirts from every US-shipping app — <b>Depop US, Vinted US, Mercari US and "
       "Poshmark US</b> — at <b>all prices</b>. Read Dec 29, 2026. Tabs are the <b>album / type</b> (Mellon "
       "Collie, Siamese Dream, Gish, Adore, Zero / star logo, bootleg / art); the menu is the <b>era</b> "
       "(90s dated / single-stitch, 00s, or undated). Nothing removed for looking modern, reprinted or fake — "
       "you decide. Prices are the seller's USD price before fees. Tap a photo to open the listing.")


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uniq = [dict(r) for r in {r["url"]: r for r in data}.values()]
    sprites.build(uniq, OUT / "photos", prefix="sa")
    sp = {r["url"]: r["sprite"] for r in uniq if r.get("sprite")}
    for r in data:
        r.pop("image", None)
        if r["url"] in sp:
            r["sprite"] = sp[r["url"]]
    data = [r for r in data if r.get("sprite")]
    front = ["Mellon Collie", "Siamese Dream", "Gish", "Adore", "Zero / star logo",
             "Bootleg / art", "Smashing Pumpkins (other)"]
    counts = Counter(r["kind"] for r in data)
    kinds = [k for k in front if k in counts]
    page = Path("inventory_finder/list_page_eras.html").read_text()
    page = re.sub(r'const ERAS=\[.*?\];',
                  'const ERAS=[["all","Any era"],["90s","90s"],["00s","00s"],["unsure","Undated"]];',
                  page, count=1)
    page = re.sub(r'const L=\{.*?\}\[r\.level\];',
                  'const L={"90s":["90s","strong"],"00s":["00s","possible"],'
                  '"unsure":["undated","search"]}[r.level];', page, count=1)
    page = (page.replace("__TITLE__", "Smashing Pumpkins — all US apps")
            .replace("__HEAD__", json.dumps("Smashing Pumpkins · Depop · Vinted · Mercari · Poshmark (US)"))
            .replace("__SUB__", json.dumps(SUB))
            .replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", '</title><meta name="claude:search" content="Smashing Pumpkins vintage '
                        'shirts Depop Vinted Mercari Poshmark US Mellon Collie Siamese Dream">', 1)
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    d = main()
    print("TOTAL", len({r["url"] for r in d}))
    print("app:", Counter(r["app"] for r in d).most_common())
    print("type:", Counter(r["kind"] for r in d).most_common())
    print("era:", Counter(r["level"] for r in d).most_common())

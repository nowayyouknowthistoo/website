"""Harborside Graphics — vintage nature/wildlife graphic tees — across every US-shipping app we can
read: Depop US, Vinted US, Mercari US, Poshmark US.

Harborside Graphics is a real vintage brand (fish, sea turtles, butterflies, endangered animals,
Maine/scenic prints). Tabs = graphic theme; menu = era (90s / possibly 90s / undated).
Usage: python -m inventory_finder.harborside
"""
import glob, json, re
from collections import Counter
from pathlib import Path
from . import bands_all_page as A
from . import gd_allapps as GD
from . import sprites

OUT = Path("output/harborside")

HARBOR = re.compile(r"harbor ?side", re.I)
TOP = re.compile(r"shirt|tee|\bt-?shirt\b|long ?sleeve|longsleeve|\btank\b|henley", re.I)
NOT_TOP = re.compile(r"loafer|\bflat\b|flats\b|\bshoe\b|\bboot\b|sandal|\bvest\b|\bhat\b|\bcap\b|"
                     r"\bbag\b|\bshort\b|shorts\b|\bpant\b|pants\b|\bsock\b|\bbelt\b|sunglass", re.I)

FISH = re.compile(r"fish|trout|bass|salmon|marlin|sea ?turtle|turtle|whale|dolphin|shark|crab|"
                  r"lobster|nautical|ocean|\bsea\b|angler|fly fishing", re.I)
WILD = re.compile(r"bear|wolf|eagle|deer|elk|moose|butterfly|\bbird\b|frog|endangered|wildlife|"
                  r"animal|owl|\bfox\b|buffalo|horse|loon|duck|heron", re.I)
SCENIC = re.compile(r"mountain|forest|\btree\b|nature|maine|national ?park|scenic|landscape|"
                    r"river|lake|sunset|\bearth\b|wilderness|canoe|camp", re.I)

NINETIES = re.compile(r"\b199\d\b|single ?stitch|\b90s\b|made in usa", re.I)
VINTAGEISH = re.compile(r"vintage|retro|\bvtg\b|deadstock", re.I)


def era(text):
    if NINETIES.search(text):
        return "90s"
    if VINTAGEISH.search(text):
        return "possible"
    return "unsure"


def kind_of(text):
    if FISH.search(text):
        return "Fish / marine"
    if WILD.search(text):
        return "Wildlife / animals"
    if SCENIC.search(text):
        return "Nature / scenic"
    return "Other Harborside"


def rows():
    out, seen = [], set()
    srcs = [
        (A.depop, sorted(glob.glob("data/crawl_harbor_depop/*.txt"))),
        (A.vinted, sorted(glob.glob("data/crawl_harbor_vinted/*.txt"))),
        (A.poshmark, sorted(glob.glob("data/crawl_harbor_posh/*.txt"))),
        (GD.mercari, sorted(glob.glob("data/crawl_harbor_mercari/*.txt"))),
    ]
    for gen, files in srcs:
        for r in gen(files):
            text = f"{r['title']} {r.get('alt','')} {r.get('brand','')}"
            if r["url"] in seen or not HARBOR.search(text):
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


SUB = ("<b>Harborside Graphics</b> — the vintage nature-graphic brand (fish, sea turtles, butterflies, "
       "endangered animals, Maine and scenic prints) — pulled from Depop US, Vinted US, Mercari US and "
       "Poshmark US. Read Dec 29, 2026. Tabs are the <b>graphic theme</b> — fish / marine, wildlife / "
       "animals, nature / scenic, or other. The menu is the <b>era</b>: <b>90s</b> (a 199x date, single "
       "stitch, made in USA), <b>possibly 90s</b> (just says vintage / retro), or <b>undated</b>. Tops only "
       "(shoes, vests and accessories left out). Nothing removed for looking modern or reprinted — you "
       "decide. Prices are the seller's USD price before fees. Tap a photo to open the listing.")


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uniq = [dict(r) for r in {r["url"]: r for r in data}.values()]
    sprites.build(uniq, OUT / "photos", prefix="hb")
    sp = {r["url"]: r["sprite"] for r in uniq if r.get("sprite")}
    for r in data:
        r.pop("image", None)
        if r["url"] in sp:
            r["sprite"] = sp[r["url"]]
    data = [r for r in data if r.get("sprite")]
    front = ["Fish / marine", "Wildlife / animals", "Nature / scenic", "Other Harborside"]
    counts = Counter(r["kind"] for r in data)
    kinds = [k for k in front if k in counts]
    page = Path("inventory_finder/list_page_eras.html").read_text()
    eras = '[["all","Any era"],["90s","90s (dated)"],["possible","Possibly 90s"],["unsure","Undated"]]'
    page = re.sub(r'const ERAS=\[.*?\];', f'const ERAS={eras};', page, count=1)
    page = re.sub(r'const L=\{.*?\}\[r\.level\];',
                  'const L={"90s":["90s","strong"],"possible":["possibly 90s","maybe"],'
                  '"unsure":["undated","search"]}[r.level];', page, count=1)
    page = (page.replace("__TITLE__", "Harborside Graphics — vintage nature tees")
            .replace("__HEAD__", json.dumps("Harborside Graphics · vintage nature tees · Depop · Vinted · Mercari · Poshmark (US)"))
            .replace("__SUB__", json.dumps(SUB))
            .replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", '</title><meta name="claude:search" content="Harborside Graphics vintage '
                        'nature wildlife fish turtle graphic tees Depop Vinted Mercari Poshmark US">', 1)
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    d = main()
    print("TOTAL", len({r["url"] for r in d}))
    print("theme:", Counter(r["kind"] for r in d).most_common())
    print("app:", Counter(r["app"] for r in d).most_common())
    print("era:", Counter(r["level"] for r in d).most_common())

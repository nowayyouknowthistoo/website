"""Red Hot Chili Peppers across all US-shipping apps (Depop/Vinted/Mercari/Poshmark), all prices.
Tabs = album/type; menu = era. Usage: python -m inventory_finder.rhcp_all"""
import glob, json, re
from collections import Counter
from pathlib import Path
from . import bands_all_page as A
from . import gd_allapps as GD
from . import sprites

OUT = Path("output/rhcp_all")
RH = re.compile(r"red hot chili|chili peppers|\brhcp\b|blood sugar sex magik|californication|by the way|"
                r"one hot minute|mother'?s milk|anthony kiedis|frusciante|under the bridge|give it away|"
                r"otherside|stadium arcadium", re.I)
RH_NO = re.compile(r"flea market|flea collar|chili recipe|hot sauce", re.I)
NON_APPAREL = re.compile(r"\b(poster|vinyl|\blp\b|\bcd\b|cassette|ticket|stub|pin|button|magazine|book|"
                         r"funko|figure|mug|sticker|patch|photo|postcard)\b", re.I)
APPAREL = re.compile(r"shirt|tee|\btank\b|long ?sleeve|hoodie|sweat|jersey|raglan", re.I)
KIND_RULES = [
    ("Blood Sugar Sex Magik", re.compile(r"blood sugar|bssm|give it away|under the bridge", re.I)),
    ("Californication", re.compile(r"californication", re.I)),
    ("By the Way", re.compile(r"by the way", re.I)),
    ("One Hot Minute", re.compile(r"one hot minute", re.I)),
    ("Mother's Milk", re.compile(r"mother'?s milk", re.I)),
    ("Asterisk logo", re.compile(r"asterisk|star logo", re.I)),
    ("Bootleg / rap / art", re.compile(r"bootleg|rap tee|single ?stitch|homemade", re.I)),
]
NINE = re.compile(r"\b199\d\b|single ?stitch|made in usa|giant|brockum|winterland", re.I)
ZERO = re.compile(r"\b200\d\b", re.I)


def kind_of(t):
    for n, rx in KIND_RULES:
        if rx.search(t):
            return n
    return "RHCP (other)"


def era(t):
    return "90s" if NINE.search(t) else ("00s" if ZERO.search(t) else "unsure")


def rows():
    out, seen = [], set()
    srcs = [(A.depop, "data/crawl_rhcp_all_depop/*.txt"), (A.vinted, "data/crawl_rhcp_all_vinted/*.txt"),
            (A.poshmark, "data/crawl_rhcp_all_posh/*.txt"), (GD.mercari, "data/crawl_rhcp_all_mercari/*.txt")]
    for gen, g in srcs:
        for r in gen(sorted(glob.glob(g))):
            t = f"{r['title']} {r.get('alt','')} {r.get('brand','')}"
            if r["url"] in seen or not RH.search(t) or RH_NO.search(t):
                continue
            if NON_APPAREL.search(t) and not APPAREL.search(t):
                continue
            seen.add(r["url"])
            src = r.get("src", "")
            app = ("Depop US" if "Depop" in src else "Vinted US" if "Vinted" in src
                   else "Mercari US" if "Mercari" in src else "Poshmark US")
            out.append({k: v for k, v in r.items() if k != "alt"} |
                       {"kind": kind_of(t), "level": era(t), "app": app,
                        "notes": [x for x in [r.get("size"), app] if x]})
    order = {"90s": 0, "00s": 1, "unsure": 2}
    out.sort(key=lambda r: (order[r["level"]], -r["usd"]))
    return out


SUB = ("Red Hot Chili Peppers from all four US-shipping apps — Depop US, Vinted US, Mercari US, Poshmark US "
       "(eBay blocks automated reads). Read Dec 29, 2026, all prices. Tabs are the album / type; the menu is "
       "the era (90s / 00s / undated). Nothing removed for looking modern, reprinted or fake — you decide. "
       "Tap a photo to open the listing.")


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uniq = [dict(r) for r in {r["url"]: r for r in data}.values()]
    sprites.build(uniq, OUT / "photos", prefix="ra")
    sp = {r["url"]: r["sprite"] for r in uniq if r.get("sprite")}
    for r in data:
        r.pop("image", None)
        if r["url"] in sp:
            r["sprite"] = sp[r["url"]]
    data = [r for r in data if r.get("sprite")]
    front = ["Blood Sugar Sex Magik", "Californication", "By the Way", "One Hot Minute",
             "Mother's Milk", "Asterisk logo", "Bootleg / rap / art"]
    counts = Counter(r["kind"] for r in data)
    kinds = [k for k in front if k in counts] + [k for k, _ in counts.most_common() if k not in front and k != "RHCP (other)"]
    if "RHCP (other)" in counts:
        kinds.append("RHCP (other)")
    page = Path("inventory_finder/list_page_eras.html").read_text()
    page = re.sub(r'const ERAS=\[.*?\];',
                  'const ERAS=[["all","Any era"],["90s","90s"],["00s","00s"],["unsure","Undated"]];', page, count=1)
    page = re.sub(r'const L=\{.*?\}\[r\.level\];',
                  'const L={"90s":["90s","strong"],"00s":["00s","maybe"],"unsure":["undated","search"]}[r.level];',
                  page, count=1)
    page = (page.replace("__TITLE__", "Red Hot Chili Peppers — all US apps")
            .replace("__HEAD__", json.dumps("Red Hot Chili Peppers · Depop · Vinted · Mercari · Poshmark (US)"))
            .replace("__SUB__", json.dumps(SUB))
            .replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", '</title><meta name="claude:search" content="Red Hot Chili Peppers RHCP '
                        'Depop Vinted Mercari Poshmark US vintage band shirts">', 1)
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    d = main()
    print("TOTAL", len({r["url"] for r in d}))
    print("app:", Counter(r["app"] for r in d).most_common())
    print("type:", Counter(r["kind"] for r in d).most_common())
    print("era:", Counter(r["level"] for r in d).most_common())

"""Nirvana & Kurt Cobain across every US-shipping marketplace I can read: Depop US, Vinted US,
Mercari US, Poshmark US. (eBay blocks automated reads.) All prices. Nothing dropped for looking
modern/reprinted — modern reprints land in the Undated bucket; you decide.

Tabs = type of shirt. Menu = era (90s / 00s / Undated).
Usage: python -m inventory_finder.nirvana_all
"""
import glob, json, re
from collections import Counter
from pathlib import Path
from . import bands_all_page as A
from . import gd_allapps as GD
from . import sprites

OUT = Path("output/nirvana_all")
FILES = sorted(glob.glob("data/crawl_nirvana_all/*.txt"))

NIR = re.compile(r"nirvana|kurt ?cobain|\bcobain\b|in utero|nevermind|smells like teen spirit|"
                 r"heart[\s-]?shaped box|come as you are|in bloom|\bbleach\b|smiley", re.I)
NIR_NO = re.compile(r"nirvana (yoga|cbd|water|spa|candle|incense|tea|soap|perfume)", re.I)
NON_APPAREL = re.compile(r"\b(poster|vinyl|\blp\b|\bcd\b|cassette|ticket|stub|pinback|\bpin\b|button|"
                         r"magazine|\bbook\b|funko|figure|\bmug\b|sticker|\bpatch\b|\bphoto\b|postcard|"
                         r"vinyl record|keychain|\bflag\b)\b", re.I)
APPAREL = re.compile(r"shirt|tee|\btank\b|long ?sleeve|longsleeve|hoodie|sweat|crew|jacket|flannel|"
                     r"\btop\b|jersey|raglan", re.I)

KIND_RULES = [
    ("Kurt Cobain", re.compile(r"kurt ?cobain|\bcobain\b", re.I)),
    ("Smiley face", re.compile(r"smiley|smile face|flower sniffin", re.I)),
    ("In Utero", re.compile(r"in utero|heart[\s-]?shaped box", re.I)),
    ("Nevermind", re.compile(r"nevermind|come as you are|smells like teen spirit", re.I)),
    ("Bleach", re.compile(r"\bbleach\b|about a girl", re.I)),
    ("Bootleg / rap / art", re.compile(r"bootleg|rap tee|parking lot|single ?stitch|homemade", re.I)),
]
NINETIES = re.compile(r"\b199\d\b|single ?stitch|made in usa|\bgiant\b|brockum|winterland|screen stars", re.I)


def kind_of(text):
    for name, rx in KIND_RULES:
        if rx.search(text):
            return name
    return "Nirvana (other)"


def era(text):
    if NINETIES.search(text):
        return "90s"
    if re.search(r"\b200\d\b", text):
        return "00s"
    return "unsure"


def rows():
    out, seen = [], set()
    for gen in (A.depop, A.vinted, A.poshmark, GD.mercari):
        for r in gen(FILES):
            text = f"{r['title']} {r.get('alt','')} {r.get('brand','')}"
            if r["url"] in seen or not NIR.search(text) or NIR_NO.search(text):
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


SUB = ("Nirvana &amp; Kurt Cobain from every US-shipping marketplace I can read — <b>Depop US, Vinted US, "
       "Mercari US and Poshmark US</b>, at <b>all prices</b>. Read Dec 29, 2026. Tabs are the <b>type</b> of "
       "shirt (Kurt Cobain, Smiley face, Nevermind, In Utero, Bleach, Bootleg/art). The menu is the <b>era</b>: "
       "90s (a 199x date, single stitch, made in USA, Giant/Brockum/Winterland/Screen Stars tag), 00s, or "
       "undated. Clothing only. Nothing removed for looking modern, reprinted or fake — reprints sit in Undated "
       "and you decide. eBay isn't here: it blocks automated reads. First page of results each search renders, "
       "across many search terms. Tap a photo to open the listing.")


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uniq = [dict(r) for r in {r["url"]: r for r in data}.values()]
    sprites.build(uniq, OUT / "photos", prefix="na")
    sp = {r["url"]: r["sprite"] for r in uniq if r.get("sprite")}
    for r in data:
        r.pop("image", None)
        if r["url"] in sp:
            r["sprite"] = sp[r["url"]]
    data = [r for r in data if r.get("sprite")]
    front = ["Kurt Cobain", "Smiley face", "Nevermind", "In Utero", "Bleach", "Bootleg / rap / art"]
    counts = Counter(r["kind"] for r in data)
    kinds = [k for k in front if k in counts] + [k for k, _ in counts.most_common() if k not in front]
    page = Path("inventory_finder/list_page_eras.html").read_text()
    eras = '[["all","Any era"],["90s","90s"],["00s","00s"],["unsure","Undated"]]'
    page = re.sub(r'const ERAS=\[.*?\];', f'const ERAS={eras};', page, count=1)
    page = re.sub(r'const L=\{.*?\}\[r\.level\];',
                  'const L={"90s":["90s","strong"],"00s":["00s","possible"],'
                  '"unsure":["undated","search"]}[r.level];', page, count=1)
    page = (page.replace("__TITLE__", "Nirvana & Kurt Cobain — all US apps")
            .replace("__HEAD__", json.dumps("Nirvana &amp; Kurt Cobain · Depop · Vinted · Mercari · Poshmark (US)"))
            .replace("__SUB__", json.dumps(SUB))
            .replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", '</title><meta name="claude:search" content="Nirvana Kurt Cobain vintage '
                        'shirts Depop Vinted Mercari Poshmark US all prices">', 1)
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    d = main()
    print("TOTAL", len({r["url"] for r in d}))
    print("app:", Counter(r["app"] for r in d).most_common())
    print("type:", Counter(r["kind"] for r in d).most_common())
    print("era:", Counter(r["level"] for r in d).most_common())

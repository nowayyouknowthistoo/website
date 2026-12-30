"""Lollapalooza festival shirts gathered from everywhere free: Vinted (all countries), Poshmark
US+CA, Mercari US, Depop US, and EU classifieds. Tabs = era (touring 1991-97 / 2000s+ Chicago /
undated); menu = colour (white / black / other). Usage: python -m inventory_finder.lolla
"""
import glob, json, re
from collections import Counter
from pathlib import Path
from . import sprites

OUT = Path("output/lolla")
ROWS = "data/lolla_rows/*.json"

LOLLA = re.compile(r"lollapalooza|\blolla\b", re.I)
NOT_APPAREL = re.compile(r"\b(poster|vinyl|\blp\b|\bcd\b|cassette|ticket|stub|laminate|pinback|\bpin\b|"
                         r"button|magazine|\bbook\b|funko|figure|\bmug\b|sticker|\bphoto\b|postcard|"
                         r"\bflag\b|tapestry|\bdvd\b|coin|keychain|patch|program)\b", re.I)
APPAREL = re.compile(r"shirt|tee|t-?shirt|long ?sleeve|longsleeve|hoodie|sweat|crew|tank|jacket|"
                     r"flannel|jersey|\btop\b|pullover|baby ?tee|camiseta|maglia", re.I)
WHITE = re.compile(r"\bwhite\b|cream|ivory|natural\b", re.I)
BLACK = re.compile(r"\bblack\b|charcoal", re.I)
YEAR = re.compile(r"\b(199[0-9]|20[0-2][0-9])\b")
TOURING = re.compile(r"single ?stitch|made in usa|brockum|giant\b|winterland|screen stars|\b199[0-7]\b", re.I)


def year_of(text):
    m = YEAR.findall(text)
    return m[0] if m else ""


def era(text):
    y = year_of(text)
    if y and 1991 <= int(y) <= 1997:
        return "touring"
    if TOURING.search(text):
        return "touring"
    if y and int(y) >= 2003:
        return "chicago"
    return "unsure"


def colour(text):
    if WHITE.search(text):
        return "white"
    if BLACK.search(text):
        return "black"
    return "other"


def rows():
    out, seen = [], set()
    for f in sorted(glob.glob(ROWS)):
        try:
            data = json.load(open(f))
        except Exception:
            continue
        for r in data:
            url = r.get("url", "")
            text = f"{r.get('title','')} {r.get('alt','')} {r.get('brand','')}"
            if not url or url in seen or not r.get("usd"):
                continue
            if not LOLLA.search(text):
                continue
            if NOT_APPAREL.search(text) and not APPAREL.search(text):
                continue
            seen.add(url)
            y = year_of(text)
            out.append({"title": (r.get("title") or "Lollapalooza listing").strip(),
                        "brand": r.get("brand", ""), "size": r.get("size", ""),
                        "usd": r["usd"], "local": r.get("local", ""),
                        "image": r.get("image", ""), "src": r.get("src", ""),
                        "where": r.get("where", ""), "url": url,
                        "kind": {"touring": "Touring era (1991-97)", "chicago": "Chicago era (2000s+)",
                                 "unsure": "Undated"}[era(text)],
                        "level": colour(text),
                        "notes": [x for x in [("yr " + y) if y else "", r.get("size"), r.get("src")] if x]})
    rank = {"Touring era (1991-97)": 0, "Chicago era (2000s+)": 1, "Undated": 2}
    out.sort(key=lambda r: (rank[r["kind"]], -r["usd"]))
    return out


SUB = ("Lollapalooza festival shirts gathered from <b>everywhere readable for free</b>: Vinted across every "
       "country site, Poshmark US &amp; Canada, Mercari US, Depop US, and European classifieds "
       "(Kleinanzeigen, Marktplaats, 2dehands, Subito). Read Dec 2026. Tabs are the <b>era</b> — touring era "
       "(1991-97, the travelling-festival years; dated tags, single stitch, made in USA), Chicago era (2000s+ "
       "permanent Grant Park run), or undated. Menu filters by <b>colour</b>. Prices converted to USD (seller "
       "price before fees). Nothing removed for looking modern, reprinted or fake — you decide. eBay, Etsy, "
       "Grailed and Leboncoin aren't here: they can't be read on the free tier. Tap a photo to open the listing.")


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uniq = [dict(r) for r in {r["url"]: r for r in data}.values()]
    sprites.build(uniq, OUT / "photos", prefix="lp")
    sp = {r["url"]: r["sprite"] for r in uniq if r.get("sprite")}
    for r in data:
        r.pop("image", None)
        if r["url"] in sp:
            r["sprite"] = sp[r["url"]]
    data = [r for r in data if r.get("sprite")]
    front = ["Touring era (1991-97)", "Chicago era (2000s+)", "Undated"]
    counts = Counter(r["kind"] for r in data)
    kinds = [k for k in front if k in counts]
    page = Path("inventory_finder/list_page_eras.html").read_text()
    eras = '[["all","Any colour"],["white","White"],["black","Black"],["other","Other"]]'
    page = re.sub(r'const ERAS=\[.*?\];', f'const ERAS={eras};', page, count=1)
    page = re.sub(r'const L=\{.*?\}\[r\.level\];',
                  'const L={"white":["white","strong"],"black":["black","possible"],'
                  '"other":["other","search"]}[r.level];', page, count=1)
    page = (page.replace("__TITLE__", "Lollapalooza — everywhere (free sources)")
            .replace("__HEAD__", json.dumps("Lollapalooza · every free marketplace · Vinted all countries + Poshmark + Mercari + Depop + EU"))
            .replace("__SUB__", json.dumps(SUB))
            .replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", '</title><meta name="claude:search" content="Lollapalooza vintage '
                        'festival shirts 1991 1992 1994 touring era all marketplaces Vinted Poshmark Depop free">', 1)
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    d = main()
    print("TOTAL", len({r["url"] for r in d}))
    print("era:", Counter(r["kind"] for r in d).most_common())
    print("colour:", Counter(r["level"] for r in d).most_common())
    print("source:", Counter(r["src"] for r in d).most_common())

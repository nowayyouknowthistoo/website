"""Red Hot Chili Peppers shirts, gathered from everywhere free: Vinted (all countries), Poshmark
US+CA, Mercari US, Depop US, and EU classifieds (Kleinanzeigen/Marktplaats/2dehands/Subito).
(eBay/Etsy/Grailed/Leboncoin aren't readable on the free tier.)

Assembles data/rhcp_rows/*.json → one page. Tabs = album/type; menu = era (90s/00s/undated).
Usage: python -m inventory_finder.rhcp_mega
"""
import glob, json, re
from collections import Counter
from pathlib import Path
from . import sprites

OUT = Path("output/rhcp_mega")
ROWS = "data/rhcp_rows/*.json"

RH = re.compile(r"red hot chili|chili peppers|\brhcp\b|blood sugar sex magik|californication|"
                r"by the way|one hot minute|mother'?s milk|anthony kiedis|frusciante|"
                r"under the bridge|give it away|otherside|stadium arcadium", re.I)
RH_NO = re.compile(r"flea market|flea collar|chili recipe|chili cook|hot sauce", re.I)
NOT_APPAREL = re.compile(r"\b(poster|vinyl|\blp\b|\bcd\b|cassette|ticket|stub|pinback|\bpin\b|button|"
                         r"magazine|\bbook\b|funko|figure|\bmug\b|sticker|\bphoto\b|postcard|\bflag\b|"
                         r"tapestry|\bdvd\b|coin|keychain|patch|\bbass\b|guitar)\b", re.I)
APPAREL = re.compile(r"shirt|tee|t-?shirt|long ?sleeve|longsleeve|hoodie|sweat|crew|tank|jacket|"
                     r"flannel|jersey|\btop\b|pullover|baby ?tee", re.I)

KIND_RULES = [
    ("Blood Sugar Sex Magik", re.compile(r"blood sugar|bssm|give it away|under the bridge", re.I)),
    ("Californication", re.compile(r"californication", re.I)),
    ("By the Way", re.compile(r"by the way", re.I)),
    ("One Hot Minute", re.compile(r"one hot minute", re.I)),
    ("Mother's Milk", re.compile(r"mother'?s milk", re.I)),
    ("Asterisk logo", re.compile(r"asterisk|star logo", re.I)),
    ("Bootleg / rap / art", re.compile(r"bootleg|rap tee|parking lot|single ?stitch|homemade", re.I)),
]


def kind_of(text):
    for name, rx in KIND_RULES:
        if rx.search(text):
            return name
    return "RHCP (other)"


def era(text):
    if re.search(r"\b199\d\b|single ?stitch|made in usa|giant|brockum|winterland|screen stars", text, re.I):
        return "90s"
    if re.search(r"\b200\d\b", text):
        return "00s"
    return "unsure"


def rows():
    from . import seen as _seen
    newset = _seen.truly_new_urls("data/rhcp_rows", "rhcp_mega")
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
            if not RH.search(text) or RH_NO.search(text):
                continue
            if NOT_APPAREL.search(text) and not APPAREL.search(text):
                continue
            seen.add(url)
            row = {"title": (r.get("title") or "RHCP listing").strip(),
                   "brand": r.get("brand", ""), "size": r.get("size", ""),
                   "usd": r["usd"], "local": r.get("local", ""),
                   "image": r.get("image", ""), "src": r.get("src", ""),
                   "where": r.get("where", ""), "url": url,
                   "kind": kind_of(text), "level": era(text),
                   "notes": [x for x in [r.get("size"), r.get("src")] if x]}
            if url in newset:
                row["new"] = 1
            out.append(row)
    order = {"90s": 0, "00s": 1, "unsure": 2}
    out.sort(key=lambda r: (order[r["level"]], -r["usd"]))
    return out


SUB = ("Red Hot Chili Peppers shirts gathered from <b>everywhere readable for free</b>: Vinted across every "
       "country site, Poshmark US &amp; Canada, Mercari US, Depop US, and European classifieds "
       "(Kleinanzeigen, Marktplaats, 2dehands, Subito). Read Dec 2026. Tabs are the <b>album / type</b>; the "
       "menu is the <b>era</b> — 90s (199x date, single stitch, made in USA), 00s, or undated. Prices "
       "converted to USD (seller price before fees). Nothing removed for looking modern, reprinted or fake — "
       "you decide. eBay, Etsy, Grailed and Leboncoin aren't here: they can't be read on the free tier. Tap a "
       "photo to open the listing.")


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uniq = [dict(r) for r in {r["url"]: r for r in data}.values()]
    sprites.build(uniq, OUT / "photos", prefix="rm")
    sp = {r["url"]: r["sprite"] for r in uniq if r.get("sprite")}
    for r in data:
        r.pop("image", None)
        if r["url"] in sp:
            r["sprite"] = sp[r["url"]]
    data = [r for r in data if r.get("sprite")]
    front = ["Blood Sugar Sex Magik", "Californication", "By the Way", "One Hot Minute",
             "Mother's Milk", "Asterisk logo", "Bootleg / rap / art", "RHCP (other)"]
    counts = Counter(r["kind"] for r in data)
    kinds = [k for k in front if k in counts]
    page = Path("inventory_finder/list_page_eras.html").read_text()
    eras = '[["all","Any era"],["90s","90s"],["00s","00s"],["unsure","Undated"]]'
    page = re.sub(r'const ERAS=\[.*?\];', f'const ERAS={eras};', page, count=1)
    page = re.sub(r'const L=\{.*?\}\[r\.level\];',
                  'const L={"90s":["90s","strong"],"00s":["00s","possible"],'
                  '"unsure":["undated","search"]}[r.level];', page, count=1)
    page = (page.replace("__TITLE__", "Red Hot Chili Peppers — everywhere (free sources)")
            .replace("__HEAD__", json.dumps("Red Hot Chili Peppers · every free marketplace · Vinted all countries + Poshmark + Mercari + Depop + EU"))
            .replace("__SUB__", json.dumps(SUB))
            .replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", '</title><meta name="claude:search" content="Red Hot Chili Peppers '
                        'vintage shirts all marketplaces worldwide Vinted Poshmark Mercari Depop free">', 1)
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    d = main()
    print("TOTAL", len({r["url"] for r in d}))
    print("type:", Counter(r["kind"] for r in d).most_common())
    print("era:", Counter(r["level"] for r in d).most_common())
    print("source:", Counter(r["src"] for r in d).most_common())

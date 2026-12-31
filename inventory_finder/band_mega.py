"""Generic 'everywhere free' band page builder. Reads data/<rowdir>/*.json (normalized row dicts
from the gather agents), filters to the band + apparel, tabs by era decade, menu by colour.
Usage: python -m inventory_finder.band_mega <slug>
"""
import glob, json, re, sys
from collections import Counter
from pathlib import Path
from . import sprites

BANDS = {
    "gd": {"rowdir": "gd_rows", "name": "Grateful Dead",
           "filter": r"grateful dead|steal your face|jerry garcia|dancing bear|terrapin|dead ?head|"
                     r"lightning bolt skull|\bsyf\b",
           "search": "Grateful Dead vintage shirts tie dye steal your face dancing bears all marketplaces free"},
    "smashing": {"rowdir": "smashing_rows", "name": "Smashing Pumpkins",
                 "filter": r"smashing pumpkins|mellon collie|siamese dream|billy corgan|\bgish\b|"
                           r"zero shirt|infinite sadness|the pumpkins",
                 "search": "Smashing Pumpkins vintage shirts Mellon Collie Siamese Dream Zero tee all marketplaces free"},
    "soundgarden": {"rowdir": "sg_rows", "name": "Soundgarden",
                    "filter": r"soundgarden|chris cornell|superunknown|badmotorfinger|black hole sun|"
                              r"louder than love|spoonman",
                    "search": "Soundgarden vintage shirts Superunknown Badmotorfinger Chris Cornell all marketplaces free"},
    "sade": {"rowdir": "sade_rows", "name": "Sade",
             "filter": r"\bsade\b|sweetest taboo|diamond life|smooth operator|lovers rock|"
                       r"stronger than pride|promise tour|sade adu",
             "search": "Sade vintage shirts tour tee Diamond Life Sweetest Taboo Smooth Operator all marketplaces free"},
    "dino": {"rowdir": "dino_rows", "name": "Dinosaur Jr",
             "filter": r"dinosaur ?jr|dinosaur junior|j ?mascis|you'?re living all over me|"
                       r"green mind|where you been|feel the pain",
             "search": "Dinosaur Jr vintage shirts J Mascis Green Mind Where You Been all marketplaces free"},
}

NOT_APPAREL = re.compile(r"\b(poster|vinyl|\blp\b|\bcd\b|cassette|ticket|stub|laminate|pinback|\bpin\b|"
                         r"button|magazine|\bbook\b|funko|figure|\bmug\b|sticker|\bphoto\b|postcard|"
                         r"\bflag\b|tapestry|\bdvd\b|coin|keychain|patch|program|\bbass\b|guitar)\b", re.I)
APPAREL = re.compile(r"shirt|tee|t-?shirt|long ?sleeve|longsleeve|hoodie|sweat|crew|tank|jacket|"
                     r"flannel|jersey|\btop\b|pullover|baby ?tee|camiseta|maglia", re.I)
WHITE = re.compile(r"\bwhite\b|cream|ivory|natural\b", re.I)
BLACK = re.compile(r"\bblack\b|charcoal", re.I)
YEAR = re.compile(r"\b(198[0-9]|199[0-9]|20[0-2][0-9])\b")
VINTAGE = re.compile(r"single ?stitch|made in usa|brockum|winterland|screen stars|\bgiant\b", re.I)


def year_of(t):
    m = YEAR.findall(t)
    return m[0] if m else ""


def era(t):
    y = year_of(t)
    if y:
        n = int(y)
        if n < 1990:
            return "80s"
        if n < 2000:
            return "90s"
        if n < 2010:
            return "00s"
        return "2010s+"
    if VINTAGE.search(t):
        return "90s"
    return "unsure"


def colour(t):
    return "white" if WHITE.search(t) else "black" if BLACK.search(t) else "other"


KMAP = {"80s": "80s", "90s": "90s (incl. single-stitch/USA)", "00s": "2000s",
        "2010s+": "2010s+", "unsure": "Undated"}


def build(slug):
    cfg = BANDS[slug]
    BAND = re.compile(cfg["filter"], re.I)
    from . import seen as _seen
    newset = _seen.truly_new_urls(f"data/{cfg['rowdir']}", slug)
    out, seen = [], set()
    for f in sorted(glob.glob(f"data/{cfg['rowdir']}/*.json")):
        try:
            data = json.load(open(f))
        except Exception:
            continue
        for r in data:
            url = r.get("url", "")
            text = f"{r.get('title','')} {r.get('alt','')} {r.get('brand','')}"
            if not url or url in seen or not r.get("usd") or not BAND.search(text):
                continue
            if NOT_APPAREL.search(text) and not APPAREL.search(text):
                continue
            seen.add(url)
            y = year_of(text)
            row = {"title": (r.get("title") or f"{cfg['name']} listing").strip(),
                   "brand": r.get("brand", ""), "size": r.get("size", ""),
                   "usd": r["usd"], "local": r.get("local", ""), "image": r.get("image", ""),
                   "src": r.get("src", ""), "where": r.get("where", ""), "url": url,
                   "kind": KMAP[era(text)], "level": colour(text),
                   "notes": [x for x in [("yr " + y) if y else "", r.get("size"), r.get("src")] if x]}
            if url in newset:
                row["new"] = 1
            out.append(row)
    rank = {"80s": 0, "90s (incl. single-stitch/USA)": 1, "2000s": 2, "2010s+": 3, "Undated": 4}
    out.sort(key=lambda r: (rank[r["kind"]], -r["usd"]))

    OUT = Path(f"output/{slug}")
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uniq = [dict(r) for r in {r["url"]: r for r in out}.values()]
    sprites.build(uniq, OUT / "photos", prefix=slug[:2])
    sp = {r["url"]: r["sprite"] for r in uniq if r.get("sprite")}
    for r in out:
        r.pop("image", None)
        if r["url"] in sp:
            r["sprite"] = sp[r["url"]]
    out = [r for r in out if r.get("sprite")]
    front = ["80s", "90s (incl. single-stitch/USA)", "2000s", "2010s+", "Undated"]
    counts = Counter(r["kind"] for r in out)
    kinds = [k for k in front if k in counts]
    sub = (f"{cfg['name']} shirts gathered from <b>everywhere readable for free</b>: Vinted across every "
           "country site, Poshmark US &amp; Canada, Mercari US, Depop US, and European classifieds. Read Dec "
           "2026. Tabs are the <b>era</b> (by dated tag, else single-stitch/made-in-USA hints); menu filters "
           "by <b>colour</b>. Prices converted to USD (seller price before fees). Nothing removed for looking "
           "modern, reprinted or fake — you decide. eBay, Etsy, Grailed and Leboncoin aren't here: they can't "
           "be read on the free tier. Tap a photo to open the listing.")
    page = Path("inventory_finder/list_page_eras.html").read_text()
    eras = '[["all","Any colour"],["white","White"],["black","Black"],["other","Other"]]'
    page = re.sub(r'const ERAS=\[.*?\];', f'const ERAS={eras};', page, count=1)
    page = re.sub(r'const L=\{.*?\}\[r\.level\];',
                  'const L={"white":["white","strong"],"black":["black","possible"],'
                  '"other":["other","search"]}[r.level];', page, count=1)
    page = (page.replace("__TITLE__", f"{cfg['name']} — everywhere (free sources)")
            .replace("__HEAD__", json.dumps(f"{cfg['name']} · every free marketplace · Vinted all countries + Poshmark + Mercari + Depop + EU"))
            .replace("__SUB__", json.dumps(sub))
            .replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(out, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", f'</title><meta name="claude:search" content="{cfg["search"]}">', 1)
    (OUT / "index.html").write_text(page)
    return out


if __name__ == "__main__":
    d = build(sys.argv[1])
    print(sys.argv[1], "TOTAL", len({r["url"] for r in d}))
    print("era:", Counter(r["kind"] for r in d).most_common())
    print("source:", Counter(r["src"] for r in d).most_common())

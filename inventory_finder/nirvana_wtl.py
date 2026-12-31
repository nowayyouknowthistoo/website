"""Every WHITE / TIE-DYE / LONG-SLEEVE Kurt Cobain & Nirvana shirt we've ever gathered.

Build-only: reads existing row JSON on disk (no fetching of listing sites; sprites downloads the
already-stored thumbnail URLs from allowlisted CDNs). Tabs = White / Tie-dye / Long sleeve; menu =
era (90s / 00s / unsure). Usage: python -m inventory_finder.nirvana_wtl
"""
import glob, json, re
from collections import Counter
from pathlib import Path
from . import sprites

OUT = Path("output/nirvana_white_tiedye")

NIR = re.compile(r"nirvana|kurt ?cobain|\bcobain\b", re.I)
WHITE = re.compile(r"\bwhite\b|cream|ivory|natural\b|bleach(ed)?", re.I)
TIEDYE = re.compile(r"tie ?dye|tie-?dyed|tiedye|dip ?dye|spiral dye|rainbow", re.I)
LONGSLV = re.compile(r"long ?sleeve|longsleeve|\bl/s\b|crew ?neck", re.I)
NOT_APPAREL = re.compile(r"\b(poster|vinyl|\blp\b|\bcd\b|cassette|ticket|stub|pinback|\bpin\b|button|"
                         r"magazine|\bbook\b|funko|figure|\bmug\b|sticker|\bphoto\b|postcard|\bflag\b|"
                         r"tapestry|\bdvd\b|coin|keychain|patch)\b", re.I)
APPAREL = re.compile(r"shirt|tee|t-?shirt|long ?sleeve|longsleeve|hoodie|sweat|crew|tank|jacket|"
                     r"flannel|jersey|\btop\b|pullover|babydoll|baby ?tee|cardigan", re.I)

# where to look for historical rows, newest/authoritative first
GLOBS = ["data/kurtmem_rows/*.json", "data/*.json", "data/vinted/*.json", "data/depop/*.json",
         "data/merch/*.json", "data/raw_bands/*.json", "data/bands90s/*.json",
         "data/nirvana*/*.json", "data/vinted_nov22/*.json", "data/seen/*.json"]


def g(r, *keys):
    for k in keys:
        v = r.get(k)
        if v:
            return v
    return ""


def era(text):
    if re.search(r"\b199\d\b|single ?stitch|made in usa|brockum|winterland|screen stars|\bgiant\b", text, re.I):
        return "90s"
    if re.search(r"\b200\d\b", text):
        return "00s"
    return "unsure"


def norm(r):
    url = g(r, "url", "link", "href")
    if not url or not isinstance(url, str):
        return None
    return {"title": str(g(r, "title", "name", "alt") or "Nirvana listing").strip(),
            "brand": str(g(r, "brand", "maker")), "size": str(g(r, "size")),
            "usd": g(r, "usd", "price_usd") or 0,
            "local": str(g(r, "local", "price", "price_str")),
            "image": g(r, "image", "img", "photo", "thumb", "image_url", "img_url"),
            "src": str(g(r, "src", "source", "site") or g(r, "where")),
            "where": str(g(r, "where", "src")), "url": url,
            "alt": str(g(r, "alt"))}


def collect():
    out, seen, files = [], set(), []
    for pat in GLOBS:
        files += glob.glob(pat)
    for f in sorted(set(files)):
        try:
            if Path(f).stat().st_size > 12_000_000 or "crawl" in f:
                continue
            data = json.load(open(f))
        except Exception:
            continue
        if not isinstance(data, list):
            continue
        for raw in data:
            if not isinstance(raw, dict):
                continue
            r = norm(raw)
            if not r or r["url"] in seen:
                continue
            text = f"{r['title']} {r['alt']} {r['brand']}"
            if not NIR.search(text):
                continue
            if NOT_APPAREL.search(text) and not APPAREL.search(text):
                continue
            td, ls, wh = TIEDYE.search(text), LONGSLV.search(text), WHITE.search(text)
            if not (td or ls or wh):
                continue
            seen.add(r["url"])
            r["kind"] = "Tie-dye" if td else "Long sleeve" if ls else "White"
            r["level"] = era(text)
            r["notes"] = [x for x in [r["size"], r["src"]] if x]
            out.append(r)
    out.sort(key=lambda r: -(r["usd"] or 0))
    return out


SUB = ("Every <b>white</b>, <b>tie-dye</b> and <b>long-sleeve</b> Kurt Cobain / Nirvana listing from "
       "<b>all the gathering we've done</b> — Vinted (all country sites), Poshmark US &amp; Canada, Mercari "
       "US, Depop and European classifieds, across every pass. Tabs split White / Tie-dye / Long sleeve; the "
       "menu filters by era (90s / 00s / unsure, from title words). Prices in USD (seller price before fees). "
       "Nothing dropped for looking modern, reprinted or fake — you decide. Tap a photo to open the listing.")


def main():
    data = collect()
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uniq = [dict(r) for r in {r["url"]: r for r in data}.values()]
    sprites.build(uniq, OUT / "photos", prefix="wt")
    sp = {r["url"]: r["sprite"] for r in uniq if r.get("sprite")}
    for r in data:
        r.pop("image", None)
        r.pop("alt", None)
        if r["url"] in sp:
            r["sprite"] = sp[r["url"]]
    data = [r for r in data if r.get("sprite")]
    front = ["White", "Tie-dye", "Long sleeve"]
    counts = Counter(r["kind"] for r in data)
    kinds = [k for k in front if k in counts]
    page = Path("inventory_finder/list_page_eras.html").read_text()
    page = (page.replace("__TITLE__", "Nirvana / Kurt Cobain — white, tie-dye & long-sleeve (everything gathered)")
            .replace("__HEAD__", json.dumps("Nirvana / Kurt Cobain · white, tie-dye &amp; long-sleeve · everything we've gathered"))
            .replace("__SUB__", json.dumps(SUB))
            .replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", '</title><meta name="claude:search" content="Nirvana Kurt Cobain white '
                        'tie dye long sleeve shirts all gathered">', 1)
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    d = main()
    print("TOTAL", len({r["url"] for r in d}))
    print("kind:", Counter(r["kind"] for r in d).most_common())

"""Kurt Cobain & Nirvana — memorial / 1994 / dated shirts, gathered from everywhere.

Assembles normalized rows that the gathering agents wrote to data/kurtmem_rows/*.json
(Vinted all countries, Poshmark US+CA, Mercari US, Depop, eBay US, and other marketplaces),
dedupes, keeps Nirvana/Kurt clothing, and builds one page.

Tabs = type (Memorial / 1994 / tribute, Kurt Cobain, Smiley face, Nirvana other).
Menu = shirt colour (white / black / other) — the user wanted mostly white, black welcome too.
Usage: python -m inventory_finder.kurtmem
"""
import glob, json, re
from collections import Counter
from pathlib import Path
from . import sprites

OUT = Path("output/kurtmem")
ROWS = "data/kurtmem_rows/*.json"

NIR = re.compile(r"nirvana|kurt ?cobain|\bcobain\b", re.I)
MEM = re.compile(r"\b1994\b|\b1967\b|1967[\s-]*1994|memorial|tribute|\brip\b|r\.i\.p|in memory|"
                 r"in loving memory|rest in peace|in memoriam|forever ?27|passed", re.I)
KURT = re.compile(r"kurt ?cobain|\bcobain\b", re.I)
SMILEY = re.compile(r"smiley|smile face|flower sniffin", re.I)
# keep clothing; drop obvious non-apparel
NOT_APPAREL = re.compile(r"\b(poster|vinyl|\blp\b|\bcd\b|cassette|ticket|stub|pinback|\bpin\b|button|"
                         r"magazine|\bbook\b|funko|figure|\bmug\b|sticker|\bphoto\b|postcard|\bflag\b|"
                         r"tapestry|vinyl record|cassette tape|\bdvd\b|coin|keychain|patch)\b", re.I)
APPAREL = re.compile(r"shirt|tee|t-?shirt|long ?sleeve|longsleeve|hoodie|sweat|crew|tank|jacket|"
                     r"flannel|jersey|\btop\b|pullover|babydoll|baby tee|cardigan", re.I)
WHITE = re.compile(r"\bwhite\b|\bcream\b|\bivory\b|\bnatural\b", re.I)
BLACK = re.compile(r"\bblack\b|\bcharcoal\b", re.I)


def kind_of(text):
    if MEM.search(text):
        return "Memorial / 1994 / tribute"
    if KURT.search(text):
        return "Kurt Cobain"
    if SMILEY.search(text):
        return "Smiley face"
    return "Nirvana (other)"


def colour(text):
    if WHITE.search(text):
        return "white"
    if BLACK.search(text):
        return "black"
    return "other"


def _newset():
    """URLs genuinely unseen anywhere in our history — flagged 'Just added' on the page.

    'New' means this listing's item id appears in the latest gather (new_*.json) and NOT in
    any earlier row store or any already-published page. Deduping only against this band's
    folder over-counted (it flagged listings we'd shown long ago on other pages).
    """
    from . import seen as _seen
    return _seen.truly_new_urls("data/kurtmem_rows", "kurtmem")


def rows():
    out, seen = [], set()
    newset = _newset()
    files = sorted(glob.glob(ROWS))
    for f in files:
        try:
            data = json.load(open(f))
        except Exception:
            continue
        for r in data:
            url = r.get("url", "")
            text = f"{r.get('title','')} {r.get('alt','')} {r.get('brand','')}"
            if not url or url in seen:
                continue
            if not NIR.search(text):
                continue
            if NOT_APPAREL.search(text) and not APPAREL.search(text):
                continue
            if not r.get("usd"):
                continue
            seen.add(url)
            row = {"title": (r.get("title") or "Nirvana listing").strip(),
                   "brand": r.get("brand", ""), "size": r.get("size", ""),
                   "usd": r["usd"], "local": r.get("local", ""),
                   "image": r.get("image", ""), "src": r.get("src", ""),
                   "where": r.get("where", ""), "url": url,
                   "kind": kind_of(text), "level": colour(text),
                   "notes": [x for x in [r.get("size"), r.get("src")] if x]}
            if url in newset:
                row["new"] = 1
            out.append(row)
    out.sort(key=lambda r: (r["kind"] != "Memorial / 1994 / tribute", -r["usd"]))
    return out


SUB = ("Kurt Cobain &amp; Nirvana shirts — the <b>memorial / 1994 / tribute</b> and dated ones especially — "
       "gathered from <b>everywhere we can read</b>: Vinted across every country site, Poshmark US &amp; Canada, "
       "Mercari US, Depop US, eBay US, and other marketplaces (Etsy, European classifieds). Read Dec 2026. Tabs "
       "are the <b>type</b> (Memorial / 1994 / tribute, Kurt Cobain, Smiley face, or other); the menu is the "
       "<b>shirt colour</b> — white, black, or other. Prices are converted to USD (seller price before fees). "
       "Nothing removed for looking modern, reprinted or fake — you decide. Tap a photo to open the listing.")


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uniq = [dict(r) for r in {r["url"]: r for r in data}.values()]
    sprites.build(uniq, OUT / "photos", prefix="km")
    sp = {r["url"]: r["sprite"] for r in uniq if r.get("sprite")}
    for r in data:
        r.pop("image", None)
        if r["url"] in sp:
            r["sprite"] = sp[r["url"]]
    data = [r for r in data if r.get("sprite")]
    front = ["Memorial / 1994 / tribute", "Kurt Cobain", "Smiley face", "Nirvana (other)"]
    counts = Counter(r["kind"] for r in data)
    kinds = [k for k in front if k in counts]
    page = Path("inventory_finder/list_page_eras.html").read_text()
    eras = '[["all","Any colour"],["white","White"],["black","Black"],["other","Other colour"]]'
    page = re.sub(r'const ERAS=\[.*?\];', f'const ERAS={eras};', page, count=1)
    page = re.sub(r'const L=\{.*?\}\[r\.level\];',
                  'const L={"white":["white","strong"],"black":["black","possible"],'
                  '"other":["other colour","search"]}[r.level];', page, count=1)
    page = (page.replace("__TITLE__", "Kurt Cobain & Nirvana — memorial & dated, everywhere")
            .replace("__HEAD__", json.dumps("Kurt Cobain &amp; Nirvana · memorial / 1994 / dated · every marketplace"))
            .replace("__SUB__", json.dumps(SUB))
            .replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", '</title><meta name="claude:search" content="Kurt Cobain Nirvana memorial '
                        '1994 tribute dated vintage shirts white black all marketplaces worldwide">', 1)
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    d = main()
    print("TOTAL", len({r["url"] for r in d}))
    print("type:", Counter(r["kind"] for r in d).most_common())
    print("colour:", Counter(r["level"] for r in d).most_common())
    print("source:", Counter(r["src"] for r in d).most_common())

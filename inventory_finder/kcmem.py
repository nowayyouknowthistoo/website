"""Kurt Cobain / Nirvana MEMORIAL shirts — the 1967-1994 ones especially — dug from EVERYWHERE,
all countries and new marketplaces (Vinted, Depop, Poshmark, Mercari via TinyFish; eBay, Grailed,
Etsy, Mercado Libre, GoTrendier, Wallapop, Yahoo Auctions JP, Vestiaire via Firecrawl).

Keeps Nirvana/Kurt apparel that is a memorial/tribute (1967-1994, RIP, in memory), a bootleg, or a
period In Utero / Nevermind print. White first, black welcome, every colour kept.
Menu = colour (white / black / other). Tabs = source site.
Usage: python -m inventory_finder.kcmem
"""
import glob, json, re
from collections import Counter
from pathlib import Path
from . import sprites

OUT = Path("output/kcmem")
ROWS = "data/kcmem_rows/*.json"

NIR = re.compile(r"nirvana|kurt ?cobain|\bcobain\b", re.I)
# memorial / bootleg / period-print signature
KEEP = re.compile(
    r"1967\D{0,6}1994|\b1967\b|\b1994\b|memorial|tribute|\brip\b|r\.?i\.?p\.?|in memory|"
    r"in loving memory|rest in peace|in memoriam|forever ?27|bootleg|boot\b|"
    r"in ?utero|nevermind|never mind", re.I)
NOT_APPAREL = re.compile(r"\b(poster|vinyl|\blp\b|\bcd\b|cassette|ticket|stub|pinback|\bpin\b|button|"
                         r"magazine|\bbook\b|funko|figure|\bmug\b|sticker|\bphoto\b|postcard|\bflag\b|"
                         r"tapestry|record|\bdvd\b|coin|keychain|patch|vinilo|revista|libro|poster)\b", re.I)
APPAREL = re.compile(r"shirt|tee|t-?shirt|long ?sleeve|longsleeve|hoodie|sweat|crew|tank|jacket|"
                     r"flannel|jersey|\btop\b|pullover|babydoll|baby tee|cardigan|playera|camiseta|"
                     r"remera|maglietta|chemise|tshirt", re.I)
WHITE = re.compile(r"\bwhite\b|\bcream\b|\bivory\b|\bnatural\b|\bbone\b|blanc|blanco|bianc|weiss|wit\b", re.I)
BLACK = re.compile(r"\bblack\b|\bcharcoal\b|noir|negro|nero|schwarz|zwart", re.I)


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
            if not NIR.search(text) or not KEEP.search(text):
                continue
            if NOT_APPAREL.search(text) and not APPAREL.search(text):
                continue
            seen.add(url)
            out.append({"title": (r.get("title") or "Kurt Cobain memorial shirt").strip(),
                        "brand": r.get("brand", ""), "size": r.get("size", ""),
                        "usd": r["usd"], "local": r.get("local", ""),
                        "image": r.get("image", ""), "src": r.get("src", ""),
                        "where": r.get("where", ""), "url": url,
                        "kind": r.get("src", "other") or "other", "level": colour(text),
                        "notes": [x for x in [r.get("size"), r.get("where")] if x]})
    # white first, then black, then by price desc
    corder = {"white": 0, "black": 1, "other": 2}
    out.sort(key=lambda r: (corder[r["level"]], -r["usd"]))
    return out


SUB = ("Kurt Cobain &amp; Nirvana <b>memorial</b> shirts — the <b>1967–1994</b> birth/death ones "
       "especially — dug from <b>everywhere we can read</b>: Vinted (all countries), Depop, Poshmark, "
       "Mercari via TinyFish, plus <b>eBay, Grailed, Etsy, Mercado Libre, GoTrendier, Wallapop, Yahoo "
       "Auctions Japan &amp; Vestiaire</b> via Firecrawl. Includes <b>bootlegs</b> and period "
       "<b>In Utero / Nevermind</b> prints. The menu is the <b>shirt colour</b> — <b>white first</b>, "
       "black welcome, every colour kept; tabs are the <b>source site</b>. Prices converted to USD "
       "(seller price before fees). Nothing removed for looking modern, reprinted or fake — you decide. "
       "Tap a photo to open the listing.")


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uniq = [dict(r) for r in {r["url"]: r for r in data}.values()]
    sprites.build(uniq, OUT / "photos", prefix="kc")
    sp = {r["url"]: r["sprite"] for r in uniq if r.get("sprite")}
    for r in data:
        r.pop("image", None)
        if r["url"] in sp:
            r["sprite"] = sp[r["url"]]
    data = [r for r in data if r.get("sprite")]
    counts = Counter(r["kind"] for r in data)
    kinds = [k for k, _ in counts.most_common()]
    page = Path("inventory_finder/list_page_eras.html").read_text()
    eras = '[["all","Any colour"],["white","White"],["black","Black"],["other","Other colour"]]'
    page = re.sub(r'const ERAS=\[.*?\];', f'const ERAS={eras};', page, count=1)
    page = re.sub(r'const L=\{.*?\}\[r\.level\];',
                  'const L={"white":["white","strong"],"black":["black","possible"],'
                  '"other":["other colour","search"]}[r.level];', page, count=1)
    page = (page.replace("__TITLE__", "Kurt Cobain memorial — 1967–1994, everywhere (white/black/any, bootlegs)")
            .replace("__HEAD__", json.dumps("Kurt Cobain &amp; Nirvana · memorial 1967–1994 · every marketplace"))
            .replace("__SUB__", json.dumps(SUB))
            .replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", '</title><meta name="claude:search" content="Kurt Cobain Nirvana '
                        'memorial 1967 1994 white black bootleg In Utero Nevermind vintage shirts all '
                        'marketplaces worldwide eBay Grailed Etsy">', 1)
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    d = main()
    print("TOTAL", len({r["url"] for r in d}))
    print("colour:", Counter(r["level"] for r in d).most_common())
    print("source:", Counter(r["kind"] for r in d).most_common())

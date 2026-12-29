"""Grateful Dead across every US-shipping marketplace I can read, where the listing text names a
year 1980-1995. Apps: Depop US, Vinted US, Mercari US, Poshmark US. (eBay blocks automated reads.)

Tabs = which app; menu = the year named in the listing (1980-1995). A listing is kept only if its
text contains an explicit 1980-1995 year and it is Grateful Dead and it is clothing.
Usage: python -m inventory_finder.gd_allapps
"""
import glob, html, json, re
from collections import Counter
from pathlib import Path
from . import bands_all_page as A
from . import sprites

OUT = Path("output/gd_allapps")
YEAR = re.compile(r"\b(198\d|199[0-5])\b")
GD = re.compile(r"grateful dead|\bdead\b|deadhead|steal your face|jerry garcia|dancing bear|"
                r"terrapin|wall of sound|europe ['`]?72|dead ?head|skull.?(and|&|n).?rose", re.I)
NON_APPAREL = re.compile(r"\b(book|softcover|hardcover|paperback|\blp\b|vinyl|\bcd\b|\bdvd\b|cassette|"
                         r"ticket|stub|pinback|\bpin\b|button|calendar|backstage|laminate|handbill|"
                         r"poster|magazine|\brecord\b|tapestry|\bmug\b|sticker|\bphoto\b|\bprint\b|"
                         r"\bbook\b|coin|\bbear\b collectible|pass\b|figure|funko|vintage softcover|"
                         r"postcard|drumhead|\bart\b|painting|\bflag\b)\b", re.I)
APPAREL = re.compile(r"shirt|tee|\btank\b|raglan|jersey|long ?sleeve|longsleeve|sweat|hoodie|crew|"
                     r"jacket|flannel|blouse|baseball|tour tee|band tee|\btop\b|pullover", re.I)

MERC_SPLIT = re.compile(r'(?=<a class="[^"]*" data-testid="ProductThumbWrapper")')


def mercari(files):
    seen = set()
    for r in A.results(files):
        if "mercari.com" not in r.get("url", ""):
            continue
        for c in MERC_SPLIT.split(r.get("text") or "")[1:]:
            href = re.search(r'href="(/us/item/[^"]+)"', c)
            if not href or href.group(1) in seen:
                continue
            name = re.search(r'data-testid="ItemName"[^>]*>([^<]+)<', c)
            alt = re.search(r'<img[^>]*\salt="([^"]*)"', c)
            price = re.search(r'ProductThumbItemPrice[^>]*>\s*\$([\d,]+(?:\.\d\d)?)', c)
            img = re.search(r'<img[^>]*\ssrc="([^"]+)"', c)
            if not price:
                continue
            seen.add(href.group(1))
            title = html.unescape((name.group(1) if name else (alt.group(1) if alt else "")).strip())
            size = re.search(r'data-size="([^"]+)"', c)
            brand = re.search(r'data-brand="([^"]+)"', c)
            image = ""
            if img:
                image = re.sub(r"width=\d+", "width=400", html.unescape(img.group(1)))
            yield {"title": title, "brand": (brand.group(1) if brand else ""),
                   "size": (size.group(1) if size else ""), "condition": "",
                   "usd": round(float(price.group(1).replace(",", ""))),
                   "local": "", "image": image, "src": "Mercari US",
                   "where": "Mercari US · ships within the US",
                   "url": f"https://www.mercari.com{href.group(1)}"}


def first_year(text):
    ys = [int(y) for y in YEAR.findall(text)]
    return str(min(ys)) if ys else None


def rows():
    out, seen = [], set()
    srcs = [
        (A.depop, sorted(glob.glob("data/crawl_gd_yr/*.txt"))),
        (A.vinted, sorted(glob.glob("data/crawl_gd_vinted/*.txt"))),
        (A.poshmark, sorted(glob.glob("data/crawl_gd_posh/*.txt"))),
        (mercari, sorted(glob.glob("data/crawl_gd_mercari/*.txt"))),
    ]
    for gen, files in srcs:
        for r in gen(files):
            text = f"{r['title']} {r.get('alt','')} {r.get('brand','')}"
            if r["url"] in seen:
                continue
            yr = first_year(text)
            if not yr or not GD.search(text):
                continue
            if NON_APPAREL.search(text) and not APPAREL.search(text):
                continue
            seen.add(r["url"])
            src = r.get("src", "")
            kind = ("Depop US" if "Depop" in src else "Vinted US" if "Vinted" in src
                    else "Mercari US" if "Mercari" in src else "Poshmark US")
            out.append({k: v for k, v in r.items() if k != "alt"} |
                       {"kind": kind, "level": yr,
                        "notes": [x for x in [r.get("size"), r.get("brand")] if x]})
    out.sort(key=lambda r: (r["level"], -r["usd"]))
    return out


SUB = ("Grateful Dead from every US-shipping marketplace I can read — <b>Depop US, Vinted US, Mercari US and "
       "Poshmark US</b> — where the listing text names a <b>year from 1980 to 1995</b>. Read Dec 29, 2026. "
       "Tabs are the <b>app</b>; the menu is the <b>year</b> named in the listing. Clothing only (books, LPs, "
       "tickets, pins, posters removed). Nothing removed for looking modern, reprinted or fake — the year is "
       "the seller's word, and you decide. eBay isn't here: it blocks automated reads. This is the first page "
       "of results each search renders, gathered across a search for every year. Tap a photo to open the listing.")


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uniq = [dict(r) for r in {r["url"]: r for r in data}.values()]
    sprites.build(uniq, OUT / "photos", prefix="ga")
    sp = {r["url"]: r["sprite"] for r in uniq if r.get("sprite")}
    for r in data:
        r.pop("image", None)
        if r["url"] in sp:
            r["sprite"] = sp[r["url"]]
    data = [r for r in data if r.get("sprite")]
    front = ["Depop US", "Vinted US", "Mercari US", "Poshmark US"]
    counts = Counter(r["kind"] for r in data)
    kinds = [k for k in front if k in counts]
    years = [str(y) for y in range(1980, 1996) if any(r["level"] == str(y) for r in data)]
    page = Path("inventory_finder/list_page_eras.html").read_text()
    eras = '[["all","Any year"],' + ",".join(f'["{y}","{y}"]' for y in years) + "]"
    page = re.sub(r'const ERAS=\[.*?\];', f'const ERAS={eras};', page, count=1)
    page = re.sub(r'const L=\{.*?\}\[r\.level\];',
                  'const L=[r.level,"strong"];', page, count=1)
    page = (page.replace("__TITLE__", "Grateful Dead 1980-1995 — all US apps")
            .replace("__HEAD__", json.dumps("Grateful Dead · 1980–1995 · Depop · Vinted · Mercari · Poshmark (US)"))
            .replace("__SUB__", json.dumps(SUB))
            .replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", '</title><meta name="claude:search" content="Grateful Dead 1980 to 1995 '
                        'dated vintage shirts Depop Vinted Mercari Poshmark US">', 1)
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    d = main()
    print("TOTAL", len({r["url"] for r in d}))
    print("app:", Counter(r["kind"] for r in d).most_common())
    print("year:", sorted(Counter(r["level"] for r in d).items()))

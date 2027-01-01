"""Disney / Pixar CAST & CREW shirts & sweatshirts for MOVIES — US only.

Promo apparel given to the cast and crew of Disney/Pixar film productions (not theme-park cast-member
uniforms). Gathered from US marketplaces only: eBay US, Grailed, Poshmark US, Mercari US, Depop US,
Etsy US, Vinted US. Tabs = source site. Usage: python -m inventory_finder.disneycrew
"""
import glob, json, re
from collections import Counter
from pathlib import Path
from . import sprites

OUT = Path("output/disneycrew")
ROWS = "data/disneycrew_rows/*.json"

DIS = re.compile(r"disney|pixar|walt disney|buena vista|touchstone|marvel studios|lucasfilm", re.I)
APPAREL = re.compile(r"shirt|tee|t-?shirt|long ?sleeve|longsleeve|hoodie|sweat|jacket|pullover|"
                     r"\btop\b|fleece|crewneck sweat|crew neck sweat", re.I)
# strong movie-crew signal: "cast" AND "crew" together, or an explicit crew/wrap phrase
_CAST = re.compile(r"\bcast\b", re.I)
_CREW = re.compile(r"\bcrew\b", re.I)
_CREWPHRASE = re.compile(r"production crew|film crew|movie crew|wrap (party|gift)|crew gift", re.I)
# exclude park/cruise/parade/uniform/neckline/race noise — not movie cast & crew
NOT_CREW = re.compile(r"crew ?neck|crewneck|pit crew|flight crew|cabin crew|cast member|cast iron|"
                      r"cruise|parade|stunt show|pleasure island|epcot|hollywood studios|animal kingdom|"
                      r"disneyland|disney world|\bwdw\b|\bparks?\b|magic kingdom|cirque|boathouse|"
                      r"disney springs|downtown disney|\buniform\b|name ?tag|costume|cosplay|"
                      r"spirit jersey|ears|\bpin\b|funko|poster|mug|figure|marathon|rundisney|"
                      r"\brace\b|\b10k\b|\b5k\b|half marathon|opening (crew|team)|restaurant|resort cast", re.I)


def _is_crew(text):
    if NOT_CREW.search(text):
        return False
    return bool(_CREWPHRASE.search(text) or (_CAST.search(text) and _CREW.search(text)))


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
            if not DIS.search(text) or not APPAREL.search(text) or not _is_crew(text):
                continue
            seen.add(url)
            out.append({"title": (r.get("title") or "Disney cast & crew shirt").strip(),
                        "brand": r.get("brand", ""), "size": r.get("size", ""),
                        "usd": r["usd"], "local": r.get("local", ""),
                        "image": r.get("image", ""), "src": r.get("src", ""),
                        "where": r.get("where", ""), "url": url,
                        "kind": r.get("src", "other") or "other", "level": "all",
                        "notes": [x for x in [r.get("size"), r.get("where")] if x]})
    out.sort(key=lambda r: -r["usd"])
    return out


SUB = ("Disney &amp; Pixar <b>cast &amp; crew</b> shirts and sweatshirts made for <b>movie</b> "
       "productions — the promo apparel given to the people who worked on the films (not theme-park "
       "cast-member uniforms). <b>US marketplaces only</b>: eBay US, Grailed, Poshmark US, Mercari US, "
       "Depop US, Etsy US and Vinted US. Tabs are the <b>source site</b>. Prices in USD. Nothing removed "
       "for looking modern or reproduced — you decide. Tap a photo to open the listing.")


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uniq = [dict(r) for r in {r["url"]: r for r in data}.values()]
    sprites.build(uniq, OUT / "photos", prefix="dc")
    sp = {r["url"]: r["sprite"] for r in uniq if r.get("sprite")}
    for r in data:
        r.pop("image", None)
        if r["url"] in sp:
            r["sprite"] = sp[r["url"]]
    data = [r for r in data if r.get("sprite")]
    counts = Counter(r["kind"] for r in data)
    kinds = [k for k, _ in counts.most_common()]
    page = Path("inventory_finder/list_page_eras.html").read_text()
    page = re.sub(r'const ERAS=\[.*?\];', 'const ERAS=[["all","Any"]];', page, count=1)
    page = re.sub(r'const L=\{.*?\}\[r\.level\];', 'const L={}[r.level];', page, count=1)
    page = (page.replace("__TITLE__", "Disney & Pixar cast & crew — movie shirts (US)")
            .replace("__HEAD__", json.dumps("Disney &amp; Pixar · cast &amp; crew movie shirts · US"))
            .replace("__SUB__", json.dumps(SUB))
            .replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", '</title><meta name="claude:search" content="Disney Pixar cast crew '
                        'movie production shirt sweatshirt vintage promo US eBay Grailed">', 1)
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    d = main()
    print("TOTAL", len({r["url"] for r in d}))
    print("source:", Counter(r["kind"] for r in d).most_common())

"""Sade tees, crewnecks and hats on every app the fetcher can read: Mercari US, Depop US, Poshmark US and Vinted (the
US, UK, EU, Australian and other country sites), split into 90s, Bravado / official, and unclear age.

Searched (Dec 28 2026): Mercari "sade shirt / vintage shirt / bravado / tour shirt / love deluxe / lovers rock shirt";
Depop "sade shirt / vintage / tour / bravado / t shirt / love deluxe / 90s / lovers rock / adu"; Poshmark "sade vintage
tee / tour shirt / bravado / love deluxe"; Vinted "sade shirt" on all 9 site groups plus "sade vintage" on vinted.com.
eBay and Etsy block the fetcher. Rockabilia has no Sade.

Groups:
  90s                 the title or tag shows a 90s sign (vinted_bands.era: strong or possible).
  Bravado / official  Bravado named in the title or tag, or official tour merch: the 2011 Soldier of Love tour,
                      2001 Lovers Rock tour, "official" / "licensed" / "tour merch" in the title.
  Unclear age         a Sade top with neither sign. Reprints, "vintage style", bootleg-style rap tees on Gildan /
                      Comfort Colors and print-on-demand listings are left out.

Usage: python -m inventory_finder.sade_all
Input: data/crawl_sade/*.txt. Output: output/sade_all/index.html + photos/.
"""
import glob
import json
import re
from collections import Counter
from pathlib import Path

from . import allapps_90s as P
from . import bands_all_page as A
from .sprites import build as build_sprites
from .vinted_bands import era
from .vinted_sade import NOT_SADE

OUT = Path("output/sade_all")
FILES = sorted(glob.glob("data/crawl_sade/*.txt"))
SADE = re.compile(r"\bsade\b|sade ?adu|love ?deluxe|lovers ?rock(?=.*sade)|diamond life(?=.*sade)", re.I)
TOP = re.compile(r"t-?shirt|\btee\b|\bshirt|crew ?neck|sweat|hoodie|long ?sleeve|\bls\b|jersey|\bcap\b|\bhat\b|snapback|"
                 r"camiseta|maglietta|koszulka|tričko|trøje|t-?skjorte|tröja|μπλούζα|top\b", re.I)
NOT_TOP = re.compile(r"\bdress\b|skirt|pants|jeans|shorts|\bbag\b|poster|vinyl|\bcd\b|\blp\b|cassette|record|book|"
                     r"sticker|\bpin\b|mug|candle|magazine|rolling stone|ebony|blanket|tapestry|phone case|necklace|earring|\bmarquis\b", re.I)
REPRINT = re.compile(r"reprint|re-?print|vintage[- ]style|retro[- ]style|inspired|unisex .*gift|\bgift\b|"
                     r"\bhandmade\b|custom|bootleg style|homage|fan ?art|\bdtg\b|comfort colou?rs?|print on demand|"
                     r"aesthetic|\bpod\b|\bmodern\b|\bgildan\b|\bretro\b|music (fan )?shirt|graphic tee\b.*\b90s\b|\b90s graphic", re.I)
# boutique brands making their own Sade tees, and non-Sade "Sade" products
NOT_OURS = re.compile(r"rouje|axel arigato|gimaguas|crewsade|cache c.ur|gathered top|\bvale\b|valley dreams|nostaltee|"
                      r"vintage dressing|marino morwood|iamhappy|bring it back|shaka|headgear classics?", re.I)
WEAK = {"says 90s", "90s", "dated 199x", "rap tee", "80s"}
REAL = re.compile(r"vintage|vtg|original|authentic|single ?stitch|\bog\b|deadstock|rare", re.I)
BRAVADO = re.compile(r"bravado", re.I)
OFFICIAL = re.compile(r"\bofficial\b|licensed|tour merch|soldier of love|2011 tour|sade 2011|lovers rock tour|"
                      r"2001 tour|lovers rock 2001|2001 lovers rock", re.I)


def kind_of(t):
    if re.search(r"\bcap\b|\bhat\b|snapback|beanie", t, re.I):
        return "hat"
    if re.search(r"crew ?neck|sweat|hoodie", t, re.I):
        return "crewneck / sweat"
    if re.search(r"long ?sleeve|\bls\b", t, re.I):
        return "long sleeve"
    return "tee"


def collect():
    rows = []
    for gen in (P.mercari(FILES), A.depop(FILES), A.poshmark(FILES), A.vinted(FILES)):
        rows += list(gen)
    return rows


def rows():
    out, seen = [], set()
    for r in collect():
        if r["url"] in seen:
            continue
        seen.add(r["url"])
        title, brand = r["title"], r.get("brand") or ""
        text = f"{title} {brand} {r.get('alt', '')}"
        if not SADE.search(text) or NOT_SADE.search(title) or NOT_TOP.search(title):
            continue
        if r["src"] in ("Mercari", "Poshmark US") and P.NOT_CLOTHES.search(title) and not TOP.search(title):
            continue
        if r["src"] != "Vinted" and not TOP.search(text):
            continue
        level, ev, tag = era(title, brand)
        bravado = BRAVADO.search(text)
        official = bravado or OFFICIAL.search(title)
        if NOT_OURS.search(text):
            continue
        if level == "possible" and set(ev) <= WEAK and not tag and not REAL.search(title):
            level = "none"     # a year or "90s" alone is how reprints are titled
        if REPRINT.search(title) and not bravado:
            continue
        if re.match(r"gildan|comfort colors|next level|bella|shein|h&m|zara|bershka|pull|primark", brand, re.I) and not official:
            continue
        if level in ("strong", "possible"):
            group = "90s"
        elif official:
            group = "Bravado / official"
        else:
            group = "Unclear age"
            level = "none" if level != "modern" else "modern"
        notes = ev + ([f"{tag} tag"] if tag and f"{tag} tag".lower() not in " ".join(ev).lower() else [])
        if bravado:
            notes.append("Bravado")
        elif official:
            notes.append("official / tour merch")
            if r["usd"] < 25 and not REAL.search(title):
                notes.append("low price: could be a reprint, check the tag")
        if group == "Unclear age" and level == "modern":
            continue
        out.append({**r, "kind": group, "level": level, "notes": notes, "cut": kind_of(title)})
    order = {"90s": 0, "Bravado / official": 1, "Unclear age": 2}
    out.sort(key=lambda r: (order[r["kind"]], -r["usd"]))
    return out


SUB = ("Sade tees, crewnecks and hats listed on Mercari, Depop, Poshmark and Vinted (every country site), read Dec 28, "
       "2026. Three groups: <b>90s</b> (the title or tag shows a 90s sign such as single stitch, a dated tour, or a "
       "Giant / Brockum / Screen Stars / Tultex tag), <b>Bravado / official</b> (Bravado named, or official tour merch "
       "such as the 2011 Soldier of Love tour), and <b>Unclear age</b> (a Sade top with neither sign, worth a look at "
       "the tag). Reprints, \"vintage style\" and print-on-demand listings are left out. eBay and Etsy block the "
       "fetcher, so they aren't here. Prices in USD before app fees (Vinted converted). Tap a photo to open the "
       "listing.")


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    build_sprites(data, OUT / "photos", prefix="sade")
    data = [r for r in data if r.get("sprite")] + [r for r in data if not r.get("sprite")]
    for r in data:
        r.pop("image", None)
        r.pop("alt", None)
        r["size"] = " · ".join(x for x in (r.pop("cut"), r.get("size")) if x)
    page = Path(__file__).with_name("list_page.html").read_text()
    page = (page.replace("__TITLE__", "Sade Shirts Everywhere").replace("__HEAD__", json.dumps("Sade on every app: 90s and Bravado"))
            .replace("__SUB__", json.dumps(SUB)).replace("__KINDS__", json.dumps(["all", "90s", "Bravado / official", "Unclear age"]))
            .replace("__DATA__", json.dumps(data).replace("</", "<\\/")))
    page = page.replace("</title>", "</title>\n<meta name=\"claude:search\" content=\"A photo grid of Sade t-shirts, crewnecks "
                        "and hats for sale on resale apps, grouped into 90s, Bravado or official tour merch, and unclear age. Filter "
                        "by group, app or era and tap a photo to open the listing. A shopping list for vintage band tees.\">", 1)
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    d = main()
    print(len(d), Counter(r["kind"] for r in d), Counter(r["src"] for r in d), sum(1 for r in d if r.get("sprite")), "with photos")

"""One list of every $50+ band listing from the saved Vinted crawls (25 country sites): Nirvana / Kurt Cobain plus
Red Hot Chili Peppers, Soundgarden, Smashing Pumpkins and Dinosaur Jr. Nothing new is fetched.

Usage: python -m inventory_finder.vinted_over50_all
Output: output/vinted_over50_all/index.html + photos/.
"""
import json
from pathlib import Path

from . import vinted_bands as B
from . import vinted_nirvana2 as N
from .sprites import build as build_sprites

OUT = Path("output/vinted_over50_all")
BANDS = ["Nirvana", *B.BANDS]


def where(url, countries):
    ship = "Australia: can ship to a UK address" if url.startswith("https://www.vinted.com.au") else "EU: ships within the EU"
    return f"{ship} · Seen in {', '.join(countries)}"


def rows():
    out = []
    for r in N.rows("over"):
        out.append({**r, "kind": "Nirvana", "notes": [r["kind"], *r["notes"]], "where": where(r["url"], r.pop("countries"))})
    for r in B.rows("over"):
        notes = [r["kind"], *r["ev"], *([f"{r['tag']} tag"] if r["tag"] and f"{r['tag']} tag" not in r["ev"] else []), *r["flags"]]
        for band in r["band"]:   # a listing naming two bands shows under both
            out.append({"title": r["title"], "brand": r["brand"], "size": r["size"], "condition": r["condition"],
                        "usd": r["usd"], "local": r["local"], "kind": band, "level": r["level"], "notes": notes,
                        "image": r["image"], "where": where(r["url"], r["countries"]), "url": r["url"]})
    out.sort(key=lambda r: -r["usd"])
    return out


SUB = ("Every band listing priced at $50 or more from the saved Vinted crawls of the 25 EU and Australian country sites "
       "(Dec 5, 2026; US and UK weren't in these crawls): Nirvana and Kurt Cobain, Red Hot Chili Peppers, Soundgarden, "
       "Smashing Pumpkins and Dinosaur Jr. Nothing is left out for looking modern; use the era menu to narrow it. The line "
       "under each listing gives the garment and any 90s sign in the title or tag: <b style=\"color:var(--strong)\">strong"
       "</b> (vintage 90s, single stitch, Giant / Brockum / Screen Stars / Winterland tag, made in USA), <b style=\"color:"
       "var(--maybe)\">possible</b> (a 199x date, memorial, bootleg wording), or <i>looks modern</i>. Prices are the "
       "seller's price before Vinted's buyer fee, in USD. Tap a photo to open the listing.")


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    build_sprites(data, OUT / "photos", prefix="over")
    data = [r for r in data if r.get("sprite")] + [r for r in data if not r.get("sprite")]
    for r in data:
        r.pop("image", None)
    page = Path(__file__).with_name("list_page.html").read_text()
    page = (page.replace("__TITLE__", "Vinted Bands $50+").replace("__HEAD__", json.dumps("$50+ on Vinted: Nirvana and the other bands"))
            .replace("__SUB__", json.dumps(SUB)).replace("__KINDS__", json.dumps(["all", *BANDS]))
            .replace("__DATA__", json.dumps(data).replace("</", "<\\/")))
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    from collections import Counter
    d = main()
    print(len(d), Counter(r["kind"] for r in d), Counter(r["level"] for r in d), sum(1 for r in d if r.get("sprite")), "with photos")

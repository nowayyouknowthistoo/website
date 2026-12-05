"""The under-$50 Nirvana / Kurt Cobain listings the under-$50 page left out (no 90s sign in the title), from the same
saved crawl of the 25 Vinted country sites (data/vinted/nirvU50). Nothing new is fetched.

Usage: python -m inventory_finder.vinted_nirvana_passed
Output: output/vinted_nirvana_passed/index.html + photos/.
"""
import json
from pathlib import Path

from .sprites import build as build_sprites
from .vinted_nirvana2 import rows

OUT = Path("output/vinted_nirvana_passed")
SUB = ("The Nirvana and Kurt Cobain clothing under $50 that the earlier under-$50 page left out, from the same crawl of "
       "the 25 Vinted country sites on Dec 5, 2026 (US and UK weren't in that crawl). These titles show no 90s sign, so many "
       "are new prints, but the photos and tags are what tell; a 90s shirt with a plain title is in here somewhere. Jewellery, "
       "jackets, bags, shoes and other products that only share the name were removed. The line under a listing marks "
       "<i>looks modern</i> where the title or tag says so (reprint, y2k, 2000s+, H&amp;M, Tultex, Gildan). Prices are the "
       "seller's price before Vinted's buyer fee, in USD. EU listings ship within the EU; Australian ones can ship to a UK "
       "address. Tap a photo to open the listing.")


def main():
    data = rows("passed")
    for r in data:
        ship = "Australia: can ship to a UK address" if r["url"].startswith("https://www.vinted.com.au") else "EU: ships within the EU"
        r["where"] = f"{ship} · Seen in {', '.join(r.pop('countries'))}"
    OUT.mkdir(parents=True, exist_ok=True)
    build_sprites(data, OUT / "photos", prefix="passed")
    data = [r for r in data if r.get("sprite")] + [r for r in data if not r.get("sprite")]
    for r in data:
        r.pop("image", None)
    page = Path(__file__).with_name("list_page.html").read_text()
    page = (page.replace("__TITLE__", "Nirvana Passed Listings").replace("__HEAD__", json.dumps(f"Nirvana under $50 on Vinted: the {len(data)} left off the first page"))
            .replace("__SUB__", json.dumps(SUB)).replace("__KINDS__", json.dumps(["all", "tee", "long sleeve", "hoodie / sweat", "hat"]))
            .replace("__DATA__", json.dumps(data).replace("</", "<\\/")))
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    from collections import Counter
    d = main()
    print(len(d), Counter(r["level"] for r in d), Counter(r["kind"] for r in d), sum(1 for r in d if r.get("sprite")), "with photos")

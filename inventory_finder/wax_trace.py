"""Wax and Threads' NOS / deadstock listings, each with its photo and one-click reverse image searches, plus what tracing found.

Input: data/wax/nos_images.json ({listing url: Etsy photo url}), built from their shop pages.
Output: output/wax_trace/wax_trace.html with photo sheets in output/wax_trace/photos/.
"""
import json
import re
from pathlib import Path
from urllib.parse import quote

from .sprites import build as build_sprites

OUT = Path("output/wax_trace")

# What tracing each item by name turned up (source = a seller holding stock, not another reseller).
TRACED = {
    "country-dick-montana": ("Possible source: the official Beat Farmers / Country Dick Montana store (countrydickmontana.com/store.html) "
                             "still sells merch directly.", "https://countrydickmontana.com/store.html"),
    "ps2-promo": ("Same 2000 launch promo shows up at resellers only (Unified Goods UK, Vision Club). No stockholder found yet.", ""),
    "del-rubio": ("Only resellers and a 2020s replica (Branko Brand). No stockholder found yet.", ""),
    "pete-droge": ("No other seller found; likely a label or management box lot.", ""),
    "white-zombie-hockey": ("Original 90s jerseys at resellers; JSR Direct (White Zombie's merch company) sells new reprints.", ""),
    "irs-records": ("Only resellers and new reprints (Cincy Shirts, Bygone Brand).", ""),
    "good-riddance": ("No stockholder found by name.", ""),
}


def title_from(url):
    slug = url.rstrip("/").split("/")[-1]
    return re.sub(r"\s+", " ", slug.replace("-", " ")).strip().capitalize()


def main():
    data = json.load(open("data/wax/nos_images.json"))
    rows = []
    for url, img in data.items():
        note, link = next(((n, l) for k, (n, l) in TRACED.items() if k in url), ("Not traced yet: use the search buttons.", ""))
        rows.append({"url": url, "title": title_from(url), "image": img, "note": note, "note_url": link})
    OUT.mkdir(parents=True, exist_ok=True)
    build_sprites(rows, OUT / "photos")
    for r in rows:
        u = quote(r["image"], safe="")
        r["lens"] = f"https://lens.google.com/uploadbyurl?url={u}"
        r["bing"] = f"https://www.bing.com/images/search?view=detailv2&iss=sbi&form=SBIVSP&sbisrc=UrlPaste&q=imgurl:{u}"
        r["yandex"] = f"https://yandex.com/images/search?rpt=imageview&url={u}"
        r["tineye"] = f"https://tineye.com/search?url={u}"
    page = Path(__file__).with_name("wax_trace.html").read_text().replace("__DATA__", json.dumps(rows).replace("</", "<\\/"))
    (OUT / "wax_trace.html").write_text(page)
    return rows


if __name__ == "__main__":
    print(len(main()))

"""Vintage shop catalogues (Shopify /products.json pages fetched through TinyFish, saved in data/shops/)."""
import glob
import json
import re

SHOP_NAMES = {"justinreed.com": "Justin Reed", "theretrorecovery.com": "The Retro Recovery", "wycovintage.com": "Wyco Vintage",
              "keepitclassiclv.com": "Keep It Classic LV", "officialvintage.com": "Official Vintage",
              "reedvintage.com": "Reed Vintage", "driftedthreads.com": "Drifted Threads"}
MD_ESC = re.compile(r"\\([_*\[\]#+\-.!`>~|()])")   # markdown escaping the fetcher adds inside the JSON text


def products():
    """Yields (shop host, product dict) for every product in the saved catalogue pages, once each."""
    seen = set()
    for f in sorted(glob.glob("data/shops/*.txt")):
        for r in json.load(open(f)).get("results", []):
            if "products.json" not in r["url"]:
                continue
            host = re.sub(r"^www\.", "", r["url"].split("/")[2])
            try:
                ps = json.loads(MD_ESC.sub(r"\1", r["text"].strip()))["products"]
            except (ValueError, KeyError):
                continue
            for p in ps:
                if (host, p["id"]) not in seen:
                    seen.add((host, p["id"]))
                    yield host, p

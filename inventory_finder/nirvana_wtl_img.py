"""White / tie-dye / long-sleeve Kurt Cobain & Nirvana page, with colour detected FROM THE PHOTO.

Title words rarely state colour, so we classify each stored thumbnail (white = bright/colourless
garment; tie-dye = several vivid hues) and union that with title-word matches. Long-sleeve stays
word-only (a photo can't show sleeve length reliably). Build-only; sprites downloads the already
stored thumbnail URLs from allowlisted CDNs. Usage: python -m inventory_finder.nirvana_wtl_img
"""
import glob, json, re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

from . import sprites
from .nirvana_wtl import GLOBS, NIR, NOT_APPAREL, APPAREL, era, norm, SUB as _SUB

OUT = Path("output/nirvana_white_tiedye")
WORD_WHITE = re.compile(r"\bwhite\b|cream|ivory|natural\b|bleach(ed)?", re.I)
WORD_TIEDYE = re.compile(r"tie ?dye|tie-?dyed|tiedye|dip ?dye|spiral dye|rainbow", re.I)
WORD_LS = re.compile(r"long ?sleeve|longsleeve|\bl/s\b|crew ?neck", re.I)


def classify(path):
    """Return (image_white, image_tiedye) from a cached thumbnail. Heuristic, conservative."""
    try:
        im = Image.open(path).convert("RGB").resize((64, 64))
    except Exception:
        return False, False
    rgb = np.asarray(im, dtype=float) / 255.0
    hsv = np.asarray(im.convert("HSV"), dtype=float) / 255.0
    H, S, V = hsv[..., 0].ravel(), hsv[..., 1].ravel(), hsv[..., 2].ravel()
    flat = rgb.reshape(-1, 3)
    # background = mean of the four 8x8 corners of the full (resized) image
    c = 8
    corners = np.concatenate([rgb[:c, :c].reshape(-1, 3), rgb[:c, -c:].reshape(-1, 3),
                              rgb[-c:, :c].reshape(-1, 3), rgb[-c:, -c:].reshape(-1, 3)])
    bg = corners.mean(axis=0)
    dist = np.sqrt(((flat - bg) ** 2).sum(axis=1))
    mask = dist > 0.18
    if mask.sum() < 0.15 * mask.size:   # garment ~= whole image (e.g. white shirt on white bg)
        mask = np.ones_like(mask)
    gS, gV, gH = S[mask], V[mask], H[mask]
    n = max(len(gV), 1)
    # WHITE: a clear share of the garment is light & near-colourless (white tees carry dark graphics,
    # so the whole garment is rarely white) — and it isn't mostly dark.
    light = ((gV > 0.75) & (gS < 0.22)).sum() / n
    image_white = light > 0.42 and gV.mean() > 0.55
    # TIE-DYE: vivid colour must cover a LARGE part of the garment across several hues — this rejects a
    # small colourful logo on a dark/plain shirt (which is not tie-dye).
    vivid = (gS > 0.40) & (gV > 0.30)
    image_tiedye = False
    if vivid.sum() > 0.35 * n:
        hues = gH[vivid]
        bins, _ = np.histogram(hues, bins=12, range=(0, 1))
        share = bins / max(bins.sum(), 1)
        image_tiedye = int((share > 0.06).sum()) >= 4
    return bool(image_white), bool(image_tiedye)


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
            if not NIR.search(text) or not r.get("image"):
                continue
            if NOT_APPAREL.search(text) and not APPAREL.search(text):
                continue
            seen.add(r["url"])
            r["_text"] = text
            out.append(r)
    return out


def main():
    rows = collect()
    print("nirvana apparel rows with image:", len(rows))
    # fetch (cached) thumbnails and classify
    with ThreadPoolExecutor(16) as ex:
        paths = list(ex.map(lambda r: sprites._fetch(r["image"]), rows))
    got = cls_w = cls_t = 0
    kept = []
    for r, p in zip(rows, paths):
        iw = it = False
        if p:
            got += 1
            iw, it = classify(p)
            cls_w += iw
            cls_t += it
        t = r["_text"]
        ww, wt, wl = WORD_WHITE.search(t), WORD_TIEDYE.search(t), WORD_LS.search(t)
        if not (iw or it or ww or wt or wl):
            continue
        r["kind"] = "Tie-dye" if (it or wt) else "Long sleeve" if wl else "White"
        r["level"] = era(t)
        r["notes"] = [x for x in [r.get("size"), r.get("src")] if x]
        kept.append(r)
    print(f"downloaded/classified {got} | image-white {cls_w} image-tiedye {cls_t}")
    kept.sort(key=lambda r: -(r["usd"] or 0))

    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uniq = [dict(r) for r in {r["url"]: r for r in kept}.values()]
    sprites.build(uniq, OUT / "photos", prefix="wt")
    sp = {r["url"]: r["sprite"] for r in uniq if r.get("sprite")}
    for r in kept:
        r.pop("image", None)
        r.pop("alt", None)
        r.pop("_text", None)
        if r["url"] in sp:
            r["sprite"] = sp[r["url"]]
    kept = [r for r in kept if r.get("sprite")]
    front = ["White", "Tie-dye", "Long sleeve"]
    counts = Counter(r["kind"] for r in kept)
    kinds = [k for k in front if k in counts]
    sub = (_SUB.replace("from title words", "from the photo where the title is silent (approximate — trust your eyes), else from title words"))
    page = Path("inventory_finder/list_page_eras.html").read_text()
    page = (page.replace("__TITLE__", "Nirvana / Kurt Cobain — white, tie-dye & long-sleeve (everything gathered)")
            .replace("__HEAD__", json.dumps("Nirvana / Kurt Cobain · white, tie-dye &amp; long-sleeve · everything we've gathered (colour read from photos)"))
            .replace("__SUB__", json.dumps(sub))
            .replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(kept, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", '</title><meta name="claude:search" content="Nirvana Kurt Cobain white '
                        'tie dye long sleeve shirts all gathered photo detected">', 1)
    (OUT / "index.html").write_text(page)
    print("TOTAL", len({r["url"] for r in kept}))
    print("kind:", counts.most_common())
    return kept


if __name__ == "__main__":
    main()

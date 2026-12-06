"""Pack product thumbnails into a few JPEG sheets so a published page can show them.

Published artifact pages can't load pictures from other sites, so each row's photo is downloaded once
(cached in data/catalogs/thumbs/), shrunk to a CELL x CELL square and placed on a 10 x 10 sheet. Rows get a
"sprite" field [sheet file, column, row] that the page turns into a CSS background position.
"""
import hashlib
import io
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen

from PIL import Image

CACHE = Path("data/catalogs/thumbs")
CELL, PER_ROW, PER_SHEET = 200, 10, 100


def _thumb_url(src):
    src = src if src.startswith("http") else "https:" + src
    if "vinted.net" in src:  # signed URLs: extra query parameters break them
        return src
    return src + ("&" if "?" in src else "?") + f"width={CELL * 2}"


def _fetch(src):
    path = CACHE / (hashlib.sha1(src.encode()).hexdigest() + ".jpg")
    if not path.exists():
        try:
            data = urlopen(Request(_thumb_url(src), headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read()
            im = Image.open(io.BytesIO(data)).convert("RGB")
            im.thumbnail((CELL, CELL))
            im.save(path, "JPEG", quality=80)
        except Exception:
            return None
    return path


def build(rows, out_dir, prefix="sheet"):
    """Adds row["sprite"] = [file name, col, row] for rows whose image could be fetched; returns the sheet files."""
    CACHE.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    todo = [r for r in rows if r.get("image")]
    with ThreadPoolExecutor(16) as ex:
        paths = list(ex.map(lambda r: _fetch(r["image"]), todo))
    got = [(r, p) for r, p in zip(todo, paths) if p]
    sheets = []
    for n in range(0, len(got), PER_SHEET):
        chunk = got[n:n + PER_SHEET]
        rows_n = (len(chunk) + PER_ROW - 1) // PER_ROW
        sheet = Image.new("RGB", (CELL * PER_ROW, CELL * rows_n), "white")
        name = f"{prefix}{n // PER_SHEET + 1}.jpg"
        for i, (r, p) in enumerate(chunk):
            im = Image.open(p)
            im.thumbnail((CELL, CELL))   # the cache holds 200px thumbs; a page may use smaller cells
            x, y = (i % PER_ROW) * CELL, (i // PER_ROW) * CELL
            sheet.paste(im, (x + (CELL - im.width) // 2, y + (CELL - im.height) // 2))
            r["sprite"] = [name, i % PER_ROW, i // PER_ROW, rows_n]
        sheet.save(out_dir / name, "JPEG", quality=72, optimize=True)
        sheets.append(out_dir / name)
    return sheets

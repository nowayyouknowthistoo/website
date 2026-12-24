"""Only the listings on the label-bands page that were not on its first version (commit b6ae9ec).

Usage: python -m inventory_finder.labels_new_only   Output: output/labels_new_only/
"""
import json
import re
import subprocess
from pathlib import Path

from . import full_hunt as F
from . import labels_pumpkins_all as L
from .newest_sort import collapse, patch_page

OUT = Path("output/labels_new_only")


def key(u):
    m = re.search(r"poshmark\.\w+/listing/(?:.*-)?([0-9a-f]{24})", u)
    return "posh:" + m.group(1) if m else re.sub(r"^https?://(www\.)?", "", u).rstrip("/")


def main():
    old = subprocess.run(["git", "show", "b6ae9ec:output/labels_pumpkins_all/index.html"], capture_output=True,
                         text=True, check=True).stdout
    seen = {key(u) for u in re.findall(r'"url":"([^"]+)"', old)}
    d = [r for r in L.rows() if key(r["url"]) not in seen]
    n = len({r["url"] for r in d})
    F.main(d, OUT, "New: Pumpkins + Sub Pop, K, Sarah bands",
           "New since the first list: Smashing Pumpkins long sleeves · Sub Pop, K, Sarah band shirts",
           f"Only the {n:,} listings that were not on the first version of the Smashing Pumpkins + Sub Pop / K / Sarah "
           "page. Almost all are from Poshmark US, searched band by band through the free GitHub search. Same tabs "
           "and matching rules as the full page; nothing removed for looking modern or fake. Tap a photo or title to "
           "open the listing.", prefix="ln")
    page = (OUT / "index.html").read_text()
    full = (L.OUT / "index.html").read_text()
    order = json.loads(re.search(r",KINDS=(\[[^\]]*\]),DATA=", full).group(1))
    m = re.search(r",KINDS=(\[[^\]]*\]),DATA=", page)
    have = set(json.loads(m.group(1)))
    page = page[:m.start(1)] + json.dumps([k for k in order if k in have] + sorted(have - set(order))) + page[m.end(1):]
    page = page.replace('<div class="price">$${r.usd}', '<div class="price">${r.usd?"$"+r.usd:"?"}')
    if 'name="claude:search"' not in page:
        page = re.sub(r"(</title>)", r'\1<meta name="claude:search" content="new listings Smashing Pumpkins Sub Pop '
                      r'K Records Sarah Records band shirts">', page, count=1)
    (OUT / "index.html").write_text(collapse(patch_page(page)))
    print("NEW", n)


if __name__ == "__main__":
    main()

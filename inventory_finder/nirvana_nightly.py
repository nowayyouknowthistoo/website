"""Nirvana / Kurt Cobain nightly rerun: same searches and page as nirvana_full_dec21, from a fresh crawl (data/crawl41).
The "Not on earlier pages" tab holds listings that weren't on the Dec 21 full list or any page before it.

Usage: python -m inventory_finder.nirvana_nightly   Output: output/nirvana_full_dec21/ (same page, refreshed)
"""
import glob
import json
import os

from . import nirvana_full_dec21 as B

B.NEW = sorted(glob.glob(os.environ.get("NV_CRAWL", "data/crawl41") + "/*.txt"))
B.SEEN = "data/seen/all_pages_dec22.json"
B.SUB = B.SUB.replace("Nirvana and Kurt Cobain full rerun, Dec 21:", "Nirvana and Kurt Cobain overnight rerun:")


def snapshot():
    """Every listing URL on earlier pages plus the Dec 21 full list, so tonight's new finds stand out."""
    old = json.load(open("data/seen/all_pages_dec21c.json"))
    keep = B.NEW, B.SEEN
    B.NEW, B.SEEN = sorted(glob.glob("data/crawl40/*.txt")), "data/seen/all_pages_dec21c.json"
    cur = {r["url"] for r in B.rows()}
    B.NEW, B.SEEN = keep
    json.dump(sorted(set(old) | cur), open(B.SEEN, "w"))
    return len(cur)


if __name__ == "__main__":
    import sys
    if "--snapshot" in sys.argv:
        print("snapshot", snapshot())
    else:
        d = B.main()
        print("TOTAL", len({r["url"] for r in d}), "NEW", len({r["url"] for r in d if r["kind"] == B.FRESH}))

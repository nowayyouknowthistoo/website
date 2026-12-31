"""Global 'have we ever shown this listing' index.

A listing is only 'just added / new' if we've never gathered or published it before —
not merely absent from one band's current row folder. This scans every row store under
data/ and every listing URL embedded in already-published pages under output/, keyed by a
normalized item id (so the same listing on vinted.de vs vinted.com, or with/without a
?referrer= query string, counts as one).
"""
import glob
import json
import re

_V = re.compile(r"/items?/(\d+)")
_D = re.compile(r"/products/([^/?#]+)")
_M = re.compile(r"/(?:us/)?item/(m?[A-Za-z0-9]+)")
_P = re.compile(r"/listing/([^/?#]+)")
_URL = re.compile(r'https?://[^\s"\\<>]+/(?:items?|products|item|listing)/[^\s"\\<>]+')


def iid(u):
    """Normalize a listing URL to a cross-domain item id."""
    u = u or ""
    for pre, rx in (("v", _V), ("d", _D), ("m", _M), ("p", _P)):
        m = rx.search(u)
        if m:
            return pre + m.group(1)
    return u.split("?")[0]


def history_ids(exclude_json=(), exclude_output_dirs=()):
    """Every item id we've gathered or published before, excluding given files/dirs.

    exclude_json: iterable of data/ json paths to skip (e.g. the current new_*.json batch).
    exclude_output_dirs: iterable of output/ subdir names to skip (e.g. the band's own page,
      whose published copy already contains the batch we're testing).
    """
    ex = set(exclude_json)
    ids = set()
    for f in glob.glob("data/**/*.json", recursive=True):
        if f in ex:
            continue
        try:
            d = json.load(open(f))
        except Exception:
            continue
        if isinstance(d, list):
            for r in d:
                if isinstance(r, dict) and r.get("url"):
                    ids.add(iid(r["url"]))
    exdirs = {d.strip("/") for d in exclude_output_dirs}
    for f in glob.glob("output/**/index.html", recursive=True):
        parts = f.split("/")
        if len(parts) > 1 and parts[1] in exdirs:
            continue
        try:
            t = open(f, encoding="utf-8", errors="ignore").read()
        except Exception:
            continue
        for u in _URL.findall(t):
            ids.add(iid(u))
    return ids


def truly_new_urls(rowdir, output_dir):
    """URLs from rowdir's new_*.json whose item id appears nowhere in prior history."""
    newf = glob.glob(f"{rowdir}/new_*.json")
    hist = history_ids(exclude_json=newf, exclude_output_dirs=[output_dir])
    out = set()
    for f in newf:
        try:
            d = json.load(open(f))
        except Exception:
            continue
        for r in d:
            u = r.get("url")
            if u and iid(u) not in hist:
                out.add(u)
    return out

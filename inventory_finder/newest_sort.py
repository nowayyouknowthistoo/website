"""Adds a "Newest first" sort to list_page.html pages built by full_hunt.F.main.

Each row gets r["new"] in 0..1 (0 = newest). Vinted rows rank by listing id (ids grow with time). Other sites rank
by their position in the fetched newest-first search pages. Ranks are per site, so sites interleave fairly.
"""
import json
import re
from collections import defaultdict

from . import rhcp_nirvana_all as R


def vid(url):
    m = re.search(r"/items/(\d+)", url)
    return int(m.group(1)) if m else 0


def add_new(d, files, fresh_files=None):
    order = {}
    for r in R.gather(files):
        order.setdefault(r["url"], len(order))
    fresh = {r["url"] for r in R.gather(fresh_files)} if fresh_files else None
    by = defaultdict(list)
    for u in {r["url"]: r for r in d}.values():
        by[u["src"]].append(u["url"])
    rank = {}
    for src, urls in by.items():
        if src == "Vinted":
            urls.sort(key=lambda u: -vid(u))
        else:
            urls.sort(key=lambda u: order.get(u, 10 ** 9))
        for i, u in enumerate(urls):
            rank[u] = round(i / max(len(urls), 1), 5)
    for r in d:
        r["new"] = rank.get(r["url"], 1)
        if fresh is not None and r["src"] != "Vinted" and r["url"] not in fresh:
            r["new"] += 1           # older crawls go after today's read (Vinted ids already carry the date)
    return d


def patch_page(page):
    old = '<option value="hi">Price high→low</option>'
    assert old in page
    page = page.replace(old, '<option value="new">Newest first</option>' + old, 1)
    old = 'rows.sort((a,b)=>s==="hi"?b.usd-a.usd:a.usd-b.usd);'
    assert old in page
    return page.replace(old, 'rows.sort((a,b)=>s==="new"?(a.new??1)-(b.new??1)||b.usd-a.usd:s==="hi"?b.usd-a.usd:a.usd-b.usd);')


def collapse(page):
    """Store each listing once with its tab list (r.ks) instead of once per tab; roughly halves the page size."""
    i = page.index(",DATA=") + len(",DATA=")
    j = page.index(";\n", i)
    data = json.loads(page[i:j].replace("<\\/", "</"))
    by = {}
    for r in data:
        k = r.pop("kind")
        if r["url"] in by:
            by[r["url"]]["ks"].append(k)
        else:
            by[r["url"]] = {**r, "ks": [k]}
    blob = json.dumps(list(by.values()), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    page = page[:i] + blob + page[j:]
    for old, new in [('FIRST=DATA.map(r=>!SEEN.has(r.url)&&SEEN.add(r.url));', 'FIRST=DATA.map(r=>SEEN.add(r.url)&&true);'),
                     ('DATA.filter(r=>r.kind===k).length', 'DATA.filter(r=>r.ks.includes(k)).length'),
                     ('(kind==="all"?FIRST[i]:r.kind===kind)', '(kind==="all"||r.ks.includes(kind))')]:
        assert old in page, old
        page = page.replace(old, new)
    return page

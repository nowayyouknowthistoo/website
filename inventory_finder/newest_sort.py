"""Adds a "Newest first" sort to list_page.html pages built by full_hunt.F.main.

Each row gets r["new"] in 0..1 (0 = newest). Vinted rows rank by listing id (ids grow with time). Other sites rank
by their position in the fetched newest-first search pages. Ranks are per site, so sites interleave fairly.
"""
import re
from collections import defaultdict

from . import rhcp_nirvana_all as R


def vid(url):
    m = re.search(r"/items/(\d+)", url)
    return int(m.group(1)) if m else 0


def add_new(d, files):
    order = {}
    for r in R.gather(files):
        order.setdefault(r["url"], len(order))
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
    return d


def patch_page(page):
    old = '<option value="hi">Price high→low</option>'
    assert old in page
    page = page.replace(old, '<option value="new">Newest first</option>' + old, 1)
    old = 'rows.sort((a,b)=>s==="hi"?b.usd-a.usd:a.usd-b.usd);'
    assert old in page
    return page.replace(old, 'rows.sort((a,b)=>s==="new"?(a.new??1)-(b.new??1)||b.usd-a.usd:s==="hi"?b.usd-a.usd:a.usd-b.usd);')

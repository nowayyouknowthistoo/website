"""Parse saved Poshmark / Depop search fetches into one candidate list."""
import json, re, sys, glob
from urllib.parse import unquote

def posh(r):
    t = r.get('text') or ''
    links = [l for l in r.get('links', []) if '/listing/' in l]
    links = list(dict.fromkeys(links))
    m = re.search(r'\n(?:Sort By: )?Relevance\n', t)
    lines = t[m.end():].split('\n') if m else []
    items, cur = [], None
    for ln in lines:
        ln = ln.strip()
        if not ln: continue
        if re.fullmatch(r'\$[\d,]+', ln):
            if cur and 'price' not in cur: cur['price'] = int(ln[1:].replace(',', ''))
            continue
        if cur and 'price' in cur and 'size' not in cur and len(ln) <= 14:
            cur['size'] = ln; continue
        cur = {'title': ln}; items.append(cur)
    imgs = {}
    for im in r.get('image_links', []):
        m = re.search(r'/posts/\d+/\d+/\d+/([0-9a-f]{24})/l_', im)
        if m: imgs.setdefault(m.group(1), im)
    out = []
    for it, l in zip(items, links):
        pid = l.rsplit('-', 1)[-1]
        out.append({**it, 'url': l, 'site': 'poshmark', 'img': imgs.get(pid)})
    return out

def depop(r):
    out = []
    p0 = [i for i in r.get('image_links', []) if 'media-photos.depop.com' in i and i.endswith('/P0.jpg')]
    p0 = list(dict.fromkeys(p0))
    for n, l in enumerate(dict.fromkeys(x for x in r.get('links', []) if '/products/' in x)):
        slug = l.rstrip('/').split('/products/')[1]
        title = re.sub(r'-[0-9a-f]{4}$', '', slug).split('-', 1)[-1].replace('-', ' ')
        out.append({'title': title, 'url': l, 'site': 'depop', 'img': p0[n] if n < len(p0) else None})
    return out

rows = {}
for f in sys.argv[1:]:
    d = json.load(open(f))
    for r in d.get('results', []):
        q = unquote(re.search(r'(?:query|q)=([^&]+)', r['url']).group(1)) if re.search(r'(?:query|q)=', r['url']) else ''
        fn = posh if 'poshmark' in r['url'] else depop if 'depop' in r['url'] else None
        if not fn: continue
        for it in fn(r):
            if it['title'].startswith('* '): continue
            row = rows.setdefault(it['url'], {**it, 'queries': []})
            row['queries'].append(q)
            if not row.get('img') and it.get('img'): row['img'] = it['img']
json.dump(list(rows.values()), open('data/fractal/candidates.json', 'w'), indent=1)
print(len(rows))

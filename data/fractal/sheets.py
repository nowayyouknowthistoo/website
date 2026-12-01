import json, re, os, sys, concurrent.futures as cf, urllib.request
from PIL import Image, ImageDraw, ImageFont
d = json.load(open('data/fractal/candidates.json'))
DROP = re.compile(r'button|polo|hoodie|jacket|dress|pants|shorts|skirt|hat\b|cap\b|socks|various sizes|reprint|kith|ed hardy|jhane barnes|shacket|blouse|leggings|bundle', re.I)
keep = [x for x in d if x.get('img') and not DROP.search(x['title']) and not DROP.search(x.get('size') or '')]
os.makedirs('data/fractal/img', exist_ok=True)
def get(i_x):
    i, x = i_x
    fn = f"data/fractal/img/{i:04d}.jpg"
    if not os.path.exists(fn):
        try:
            req = urllib.request.Request(x['img'], headers={'User-Agent': 'Mozilla/5.0'})
            open(fn, 'wb').write(urllib.request.urlopen(req, timeout=20).read())
        except Exception as e:
            return i, None
    return i, fn
for i, x in enumerate(keep): x['n'] = i
with cf.ThreadPoolExecutor(16) as ex:
    res = dict(ex.map(get, enumerate(keep)))
json.dump(keep, open('data/fractal/screen.json', 'w'), indent=1)
ok = [i for i in res if res[i]]
print(len(keep), 'kept', len(ok), 'downloaded')
S, C = 220, 6
out = '/tmp/claude-0/-home-user-website/76f864a4-6699-539c-9c6c-d929f95969d6/scratchpad/sheets'
os.makedirs(out, exist_ok=True)
for s in range(0, len(ok), 30):
    chunk = ok[s:s+30]
    rows = (len(chunk) + C - 1) // C
    sheet = Image.new('RGB', (C*S, rows*(S+18)), 'white')
    dr = ImageDraw.Draw(sheet)
    for k, i in enumerate(chunk):
        try:
            im = Image.open(res[i]).convert('RGB'); im.thumbnail((S, S))
        except Exception: continue
        x, y = (k % C)*S, (k//C)*(S+18)
        sheet.paste(im, (x, y+18))
        dr.rectangle([x, y, x+40, y+16], fill='red'); dr.text((x+3, y+2), str(i), fill='white')
    sheet.save(f'{out}/s{s//30:02d}.jpg', quality=80)
print(sorted(os.listdir(out)))

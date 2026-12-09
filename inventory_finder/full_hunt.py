"""Every price, every listing: the full band list from Vinted (all country sites) and Depop US, with a combined
long-sleeve tab.

Each band was searched on all 9 Vinted site groups sorted price high to low, paging until the results stopped
naming the band (10 pages max), and on Depop as "<band>" and "<band> vintage" across four price bands. Nirvana and
Kurt Cobain reuse the Dec 5-8 crawls. A listing is kept when its title names the band (or the band is the seller's
brand) and it is clothing. Nothing is dropped for looking modern; each listing carries the 90s label from
vinted_nirvana2.label. Grateful Dead is limited to $60 and under, as asked.

Usage: python -m inventory_finder.full_hunt [--dry]
Input: data/crawl6/ plus the earlier crawls. Output: output/full_hunt/index.html + photos/.
"""
import glob
import json
import re
from collections import Counter
from pathlib import Path

from . import bands_all_page as A
from . import sprites
from .bands90s_hunt import NOT_TOP

OUT = Path("output/full_hunt")
FILES = (glob.glob("data/crawl6/*.txt") + glob.glob("data/crawl5/*.txt") + glob.glob("data/crawl4/*.txt")
         + glob.glob("data/crawl3/*.txt") + glob.glob("data/crawl2/*.txt") + glob.glob("data/vinted/nirv50/*.*")
         + glob.glob("data/vinted/nirvU50/*.*") + glob.glob("data/depop/*.*"))
BANDS = [
    ("Alice In Chains", r"alice ?in ?chains|\baic\b|layne|staley|cantrell|jar of flies|facelift"),
    ("Soundgarden", r"sound ?garden|chris cornell|badmotorfinger|superunknown"),
    ("Foo Fighters", r"foo ?fighters?|grohl"),
    ("Smashing Pumpkins", r"smashing ?pumpkins?|siamese dream|mellon ?collie|corgan"),
    ("Lollapalooza", r"lollapalooza"),
    ("Radiohead", r"radiohead|thom yorke|ok computer|\bthe bends\b|pablo honey"),
    ("Pearl Jam", r"pearl ?jam|eddie vedder|vitalogy"),
    ("Pixies", r"\bpixies\b|surfer rosa|doolittle|bossanova"),
    ("The Cure", r"\bthe cure\b|robert smith|disintegration|wish tour|kiss me kiss me"),
    ("Rage Against the Machine", r"rage against|\bratm\b|evil empire"),
    ("Meat Puppets", r"meat ?puppets"),
    ("L7", r"\bl-?7\b"),
    ("Mudhoney", r"mudhoney"),
    ("Dinosaur Jr", r"dinosaur ?jr|dinosaur junior|j ?mascis"),
    ("Marilyn Manson", r"\bmanson\b|antichrist superstar|mechanical animals"),
    ("Nine Inch Nails", r"nine ?inch ?nails|\bnin\b|reznor|downward spiral|pretty hate machine"),
    ("Red Hot Chili Peppers", r"red ?hot ?chil+i|\brhcp\b|chili peppers|blood ?sugar ?sex"),
    ("Freaknik", r"freak ?ni[ck]k?\b"),
    ("Lush", r"\blush\b(?=.*\b(band|tour|4ad|shoegaze|spooky|split|lovelife|berenyi|19[89]\d|[89]0'?s|concert)\b)"
             r"|\b(band|tour|4ad|shoegaze|spooky|lovelife)\b.*\blush\b"),
    ("The Sundays", r"\bthe sundays\b"),
    ("Metallica", r"metallica"),
    ("The Smiths / Morrissey", r"\bthe smiths\b|morrissey"),
    ("The Offspring", r"\boffspring\b"),
    ("Mosquitohead", r"mosquito ?head"),
    ("Helmet", r"\bhelmet\b(?=.*\b(band|tour|meantime|betty|aftertaste|strap it on|unsung|amrep|19[89]\d|[89]0'?s|concert)\b)"
               r"|\b(band|tour)\b.*\bhelmet\b"),
    ("Dead Kennedys", r"dead ?kennedys|jello biafra"),
    ("Grateful Dead (under $60)", r"grateful ?dead|jerry garcia|steal your face|dancing bears?"),
    ("Cocteau Twins", r"cocteau"),
]
BAND_RE = [(n, re.compile(p, re.I)) for n, p in BANDS]
# "metallica" is also Italian/Spanish for metallic (maglia metallica, tunica metallica ...)
NOT_METALLICA = re.compile(r"(maglia|tunica|gonna|abito|vestito|camicetta|blusa|canotta|rete|filo|effetto|giacca|"
                           r"chaqueta|falda|vestido|borsa)\s+(\w+\s+)?metallica|metallica\s+(oro|argento|"
                           r"dorada|plateada|silver|gold)|lurex|lam[ée]\b|paillettes", re.I)
COBAIN = re.compile(r"cobain|kobain", re.I)
LONG = re.compile(r"long ?sleeve|longsleeve|\bl/?s\b|manches? longues?|manga (larga|comprida)|langarm|manica lunga|"
                  r"maniche lunghe|d(ł|l)ugi (r(ę|e)kaw|rekaw)|dlouh(ý|y) rukáv|lange mouw|langærm|pitkähihainen|"
                  r"μακρυμάνικο", re.I)


def bands_of(title, brand):
    out = [n for n, p in BAND_RE if p.search(title) and not (n == "Metallica" and NOT_METALLICA.search(title))]
    if not out and brand:
        out = [n for n, p in BAND_RE if p.search(brand) and n not in ("Lush", "Helmet", "Marilyn Manson")]
    old = A.bands_of(title, brand)   # Nirvana and Hole with their false-positive guards
    if "Nirvana" in old:
        out.insert(0, "Nirvana")
    if COBAIN.search(title):
        out.insert(1 if out[:1] == ["Nirvana"] else 0, "Kurt Cobain")
    if "Hole" in old:
        out.append("Hole / Courtney Love")
    elif re.search(r"courtney love", title, re.I):
        out.append("Hole / Courtney Love")
    return out


def rows(files=None, band_fn=None):
    files, band_fn = files or FILES, band_fn or bands_of
    out, seen = [], set()
    for gen in (A.vinted, A.depop):
        for r in gen(files):
            alt = r.pop("alt", "")
            text = f"{r['title']} {alt}"
            if r["url"] in seen or r["usd"] > 50000 or A.junk(text, r["brand"]) or NOT_TOP.search(text):
                continue
            seen.add(r["url"])
            bands = [b for b in band_fn(r["title"], r["brand"]) if not (b.startswith("Grateful") and r["usd"] > 60)]
            if not bands:
                continue
            level, notes = A.notes_for(r["title"], r["brand"])
            if LONG.search(text) and "long sleeve" not in notes:
                notes[0] = "long sleeve"
            if re.search(r"concert|tour|lollapalooza|festival", r["title"], re.I):
                notes.append("tour / concert")
            for band in dict.fromkeys(bands):
                out.append({**r, "kind": band, "level": level, "notes": notes})
            if notes[0] == "long sleeve":
                out.append({**r, "kind": "Long sleeves (all bands)", "level": level,
                            "notes": notes + [" / ".join(dict.fromkeys(bands))]})
    out.sort(key=lambda r: -r["usd"])
    return out


SUB = ("Every price, every listing for the bands you listed, from Vinted on all of its country sites and Depop US, "
       "read Dec 9, 2026. Each band was searched on every Vinted site from the priciest down, page after page until "
       "the results stopped naming the band, and on Depop as \"band\" and \"band vintage\" across four price ranges. "
       "Grateful Dead is $60 and under, as you asked. Nothing is left out for looking modern; you decide. "
       "<b>Long sleeves (all bands)</b> collects every long sleeve from every band in one tab. Pick <b>90s signs</b> "
       "in the era menu to see the likely originals. The line under each listing gives the garment and any 90s sign "
       "in the title or tag: <b style=\"color:var(--strong)\">strong</b> (vintage 90s, single stitch, Giant / Brockum "
       "/ Winterland / Screen Stars tag, made in USA), <b style=\"color:var(--maybe)\">possible</b> (a 199x date, tour "
       "wording with an old tag, bootleg), or <i>looks modern</i>. Prices are the seller's price in USD before fees. "
       "Tap a photo to open the listing.")


def main(data=None, out=OUT, title="Full Band Shirt Hunt",
         head="Your band list, every price: Vinted every country + Depop", sub=SUB, prefix="f"):
    data = rows() if data is None else data
    OUT = out
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200   # fewer sheet files: a publish takes at most 255
    uniq = list({r["url"]: r for r in data}.values())
    uniq = [dict(r) for r in uniq]
    sprites.build(uniq, OUT / "photos", prefix=prefix)
    sp = {r["url"]: r["sprite"] for r in uniq if r.get("sprite")}
    for r in data:
        r.pop("image", None)
        if r["url"] in sp:
            r["sprite"] = sp[r["url"]]
    data = [r for r in data if r.get("sprite")] + [r for r in data if not r.get("sprite")]
    counts = Counter(r["kind"] for r in data)
    kinds = ["Long sleeves (all bands)"] + [k for k, _ in counts.most_common() if k != "Long sleeves (all bands)"]
    page = Path(__file__).with_name("list_page.html").read_text()
    page = (page.replace("__TITLE__", title)
            .replace("__HEAD__", json.dumps(head))
            .replace("__SUB__", json.dumps(sub)).replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    import sys
    d = rows() if "--dry" in sys.argv else main()
    print(len(d), len({r["url"] for r in d}), Counter(r["level"] for r in d), Counter(r["src"] for r in d))
    print(Counter(r["kind"] for r in d).most_common())

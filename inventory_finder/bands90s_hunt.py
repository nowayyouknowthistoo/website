"""90s / original shirts for a long list of bands and artists, $50 and up, from Vinted (every country site) and Depop US.

Same method as the Nirvana $50+ list: each band searched on all 9 Vinted site groups sorted price high to low with a
$50 floor (page 2 where page 1 was full), plus Depop "<band> vintage" at $50+. A listing is kept when its title names
the band (or the band is the seller-chosen brand), it is clothing, and it costs $50+. Nothing is dropped for looking
modern; each listing carries the 90s label (strong / possible / looks modern) from vinted_nirvana2.label.

Usage: python -m inventory_finder.bands90s_hunt
Input: data/crawl5/. Output: output/bands90s_hunt/index.html + photos/.
"""
import glob
import json
import re
from collections import Counter
from pathlib import Path

from . import bands_all_page as A
from .sprites import build as build_sprites

OUT = Path("output/bands90s_hunt")
BANDS = [
    ("Alice In Chains", r"alice ?in ?chains|\baic\b|layne|staley|cantrell|\bdirt\b.*alice|jar of flies|facelift"),
    ("Soundgarden", r"sound ?garden|chris cornell|badmotorfinger|superunknown"),
    ("Foo Fighters / Dave Grohl", r"foo ?fighters?|grohl"),
    ("Smashing Pumpkins", r"smashing ?pumpkins?|siamese dream|mellon ?collie|corgan"),
    ("Lollapalooza", r"lollapalooza"),
    ("Radiohead", r"radiohead|thom yorke|ok computer|\bthe bends\b|pablo honey|kid ?a\b"),
    ("Pearl Jam", r"pearl ?jam|eddie vedder|vitalogy"),
    ("Hole / Courtney Love", A.HOLE.pattern),
    ("Pixies", r"\bpixies\b|surfer rosa|doolittle|bossanova"),
    ("Deftones", r"deftones|white pony|around the fur"),
    ("Stone Temple Pilots", r"stone ?temple ?pilots?|\bstp\b|scott weiland"),
    ("Green Day", r"green ?day|dookie|billie joe"),
    ("Psychic TV", r"psychic ?tv|genesis p-?orridge|throbbing gristle"),
    ("Oasis", r"\boasis\b|gallagher|definitely maybe|morning glory|knebworth"),
    ("Wu-Tang / Wu Wear", r"wu[- ]?tang|wu[- ]?wear|\bwutang"),
    ("Pink Floyd", r"pink ?floyd|dark side of the moon|division bell|the wall\b"),
    ("The Cure", r"\bthe cure\b|robert smith|disintegration|wish tour|kiss me kiss me"),
    ("Rage Against the Machine", r"rage against|\bratm\b|evil empire"),
    ("Meat Puppets", r"meat ?puppets"),
    ("L7", r"\bl7\b|\bl-7\b"),
    ("Madonna", r"madonna|blond ambition|girlie show|who'?s that girl"),
    ("Sex Pistols", r"sex ?pistols|sid vicious|johnny rotten|never mind the bollocks"),
    ("Fear and Loathing / Ralph Steadman", r"fear (and|&) loathing|steadman|hunter s\.? thompson|gonzo"),
    ("Mudhoney", r"mudhoney"),
    ("Morrissey / The Smiths", r"morrissey|the smiths"),
    ("Dinosaur Jr", r"dinosaur ?jr|dinosaur junior|j ?mascis"),
    ("Marilyn Manson", r"marilyn ?manson|antichrist superstar|mechanical animals"),
    ("Dr. Dre / Up in Smoke", r"\bdr\.? ?dre\b|up in smoke tour|the chronic|death row"),
]
BAND_RE = [(n, re.compile(p, re.I)) for n, p in BANDS]
# bags, hats and other non-shirts in the languages Vinted uses (titles often skip the English word)
NOT_TOP = re.compile(r"\b(torebka|torba|borsa|borsetta|bolso|bolsa|sac à main|tasche|handtasche|kabelka|taske|mala|"
                     r"gorro|gorra|cappello|czapka|mütze|hat|cap|beanie|louis vuitton|výmena|purse|clutch|wallet|"
                     r"perfume|parfum|vase|lamp|figure|figurine|doll)\b", re.I)


def bands_of(title, brand):
    out = [n for n, p in BAND_RE if p.search(title)]
    return out or [n for n, p in BAND_RE if brand and p.search(brand) and n not in ("Madonna",)]


def rows():
    files = glob.glob("data/crawl5/*.txt")
    out, seen = [], set()
    for gen in (A.vinted, A.depop):
        for r in gen(files):
            alt = r.pop("alt", "")
            if r["usd"] < 50 or r["url"] in seen or A.junk(f"{r['title']} {alt}", r["brand"]) or NOT_TOP.search(f"{r['title']} {alt}"):
                continue
            seen.add(r["url"])
            level, notes = A.notes_for(r["title"], r["brand"])
            if re.search(r"concert|tour|lollapalooza|festival", r["title"], re.I):
                notes.append("tour / concert")
            for band in bands_of(r["title"], r["brand"]):
                out.append({**r, "kind": band, "level": level, "notes": notes})
    out.sort(key=lambda r: -r["usd"])
    return out


SUB = ("90s and original concert shirts, $50 and up, for the bands and artists you listed, from Vinted on all of its "
       "country sites and Depop US. Read Dec 8, 2026, the same way as the Nirvana $50+ list: every band searched on "
       "each Vinted site from the priciest down to $50, plus Depop \"band vintage\" listings at $50+. Nothing is left "
       "out for looking modern; pick <b>90s signs</b> in the era menu to see the likely originals. The line under each "
       "listing gives the garment and any 90s sign in the title or tag: <b style=\"color:var(--strong)\">strong</b> "
       "(vintage 90s, single stitch, Giant / Brockum / Winterland / Screen Stars tag, made in USA), <b style=\"color:"
       "var(--maybe)\">possible</b> (a 199x date, tour wording with an old tag, bootleg), or <i>looks modern</i>. "
       "Prices are the seller's price in USD before fees. Tap a photo to open the listing.")


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    build_sprites(data, OUT / "photos", prefix="h")
    data = [r for r in data if r.get("sprite")] + [r for r in data if not r.get("sprite")]
    for r in data:
        r.pop("image", None)
    kinds = [k for k, _ in Counter(r["kind"] for r in data).most_common()]
    page = Path(__file__).with_name("list_page.html").read_text()
    page = (page.replace("__TITLE__", "90s Band Shirts Hunt").replace("__HEAD__", json.dumps("90s and original band shirts, $50+: Vinted every country + Depop"))
            .replace("__SUB__", json.dumps(SUB)).replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    import sys
    d = rows() if "--dry" in sys.argv else main()
    print(len(d), Counter(r["level"] for r in d), Counter(r["src"] for r in d))
    print(Counter(r["kind"] for r in d).most_common())

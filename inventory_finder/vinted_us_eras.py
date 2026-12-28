"""Vinted US (vinted.com) only: vintage / 90s / 00s band shirts sitting on the site now.

Band tabs across the top (as normal) plus an era menu with three buckets: 90s, 00s, and
Unsure (vintage but no clear decade). Older listings are welcome; only listings that carry a
vintage or decade signal are kept — plain modern listings are dropped. You decide real/fake.

Input : data/crawl_vus/*.txt  (one Vinted US catalog search per band)
Output: output/vinted_us_eras/index.html + photos/
Usage : python -m inventory_finder.vinted_us_eras
"""
import glob
import json
import re
from collections import Counter
from pathlib import Path

from . import bands_all_page as A
from . import sprites

OUT = Path("output/vinted_us_eras")
FILES = sorted(glob.glob("data/crawl_vus/*.txt"))

# (band tab name, title/brand regex, Vinted US search_text). Order roughly by how you named them.
BANDS = [
    ("Nirvana", r"nirvana", "nirvana"),
    ("Kurt Cobain", r"kurt ?cobain|\bcobain\b", None),          # no own search; tagged from the nirvana page
    ("Pearl Jam", r"pearl ?jam|eddie vedder|vitalogy|\bvs\.? pearl", "pearl jam"),
    ("Soundgarden", r"sound ?garden|chris cornell|badmotorfinger|superunknown", "soundgarden"),
    ("Alice in Chains", r"alice ?in ?chains|\baic\b|layne staley|cantrell|jar of flies|facelift|dirt tour", "alice in chains"),
    ("Smashing Pumpkins", r"smashing ?pumpkins?|siamese dream|mellon ?collie|billy corgan", "smashing pumpkins"),
    ("Green Day", r"green ?day|dookie|billie joe|insomniac|nimrod|kerplunk", "green day"),
    ("Red Hot Chili Peppers", r"red ?hot ?chil+i|\brhcp\b|chili peppers|blood ?sugar ?sex|californication", "red hot chili peppers"),
    ("Nine Inch Nails", r"nine ?inch ?nails|\bnin\b|trent reznor|downward spiral|pretty hate machine|\bbroken\b", "nine inch nails"),
    ("Slayer", r"\bslayer\b|reign in blood|seasons in the abyss|south of heaven|divine intervention", "slayer"),
    ("Sepultura", r"sepultura|roots bloody|chaos ?a\.?d|\barise\b|beneath the remains", "sepultura"),
    ("Patti Smith", r"patti ?smith|\bhorses\b", "patti smith"),
    ("Radiohead", r"radiohead|thom yorke|ok computer|\bthe bends\b|pablo honey|\bkid a\b", "radiohead"),
    ("Sade", r"\bsade\b", "sade"),
    ("Dinosaur Jr", r"dinosaur ?jr|dinosaur junior|j ?mascis", "dinosaur jr"),
    ("Sub Pop", r"\bsub ?pop\b", "sub pop"),
    ("Dr Dre", r"dr\.? ?dre|the chronic|\bn\.?w\.?a\b|death row records", "dr dre"),
    ("Butthole Surfers", r"butthole ?surfers", "butthole surfers"),
    ("Sonic Youth", r"sonic ?youth|daydream nation|goo tour|dirty tour|washing machine", "sonic youth"),
    ("Mudhoney", r"mudhoney|superfuzz", "mudhoney"),
    ("Hole / Courtney Love", r"courtney love|\bhole\b(?=.*\b(band|tour|live through this|celebrity skin|courtney|pretty on the inside)\b)", "courtney love"),
    ("Foo Fighters", r"foo ?fighters?|dave grohl", "foo fighters"),
    ("Rage Against the Machine", r"rage against|\bratm\b|evil empire|battle of los angeles", "rage against the machine"),
    ("Marilyn Manson", r"marilyn ?manson|antichrist superstar|mechanical animals|\bmanson\b", "marilyn manson"),
    ("Tool", r"\btool\b(?=.*\b(band|tour|aenima|lateralus|undertow|maynard|opiate|concert|19\d\d|200\d)\b)|aenima|lateralus|undertow tour", "tool band"),
    ("Korn", r"\bkorn\b|follow the leader|jonathan davis|\bissues\b", "korn"),
    ("Deftones", r"deftones|around the fur|white pony|chino moreno", "deftones"),
    ("System of a Down", r"system of a down|\bsoad\b|toxicity|serj tankian", "system of a down"),
    ("Pantera", r"pantera|cowboys from hell|vulgar display|far beyond driven|dimebag", "pantera"),
    ("Megadeth", r"megadeth|rust in peace|countdown to extinction|dave mustaine", "megadeth"),
    ("Metallica", r"metallica|master of puppets|ride the lightning|and justice for all|kill ?em all", "metallica"),
    ("Misfits / Danzig", r"misfits|danzig|crimson ghost|glenn danzig", "misfits"),
    ("Ramones", r"ramones|gabba gabba|rocket to russia", "ramones"),
    ("The Cure", r"\bthe cure\b|robert smith|disintegration|wish tour|kiss me kiss me", "the cure"),
    ("The Smiths / Morrissey", r"\bthe smiths\b|morrissey", "morrissey"),
    ("Pixies", r"\bpixies\b|surfer rosa|doolittle|bossanova", "pixies"),
    ("Beastie Boys", r"beastie ?boys|ill communication|check your head|licensed to ill", "beastie boys"),
    ("Weezer", r"\bweezer\b|pinkerton|blue album", "weezer"),
    ("Blink-182", r"blink[\s-]?182|enema of the state|dude ranch", "blink 182"),
    ("The Offspring", r"\boffspring\b|smash tour|americana tour|ixnay", "offspring"),
    ("Rancid", r"\brancid\b|and out come the wolves", "rancid"),
    ("Bikini Kill", r"bikini ?kill|riot grrrl|kathleen hanna", "bikini kill"),
    ("L7", r"\bl-?7\b", "l7 band"),
    ("Melvins", r"\bmelvins\b|houdini", "melvins"),
    ("Screaming Trees", r"screaming ?trees|mark lanegan|sweet oblivion", "screaming trees"),
    ("Stone Temple Pilots", r"stone temple pilots|\bstp\b|scott weiland|purple tour", "stone temple pilots"),
    ("Faith No More", r"faith no more|mike patton|angel dust|the real thing", "faith no more"),
    ("Primus", r"\bprimus\b|les claypool|sailing the seas|tales from the punchbowl", "primus"),
    ("Type O Negative", r"type o negative|peter steele|bloody kisses|october rust", "type o negative"),
]
BAND_RE = [(n, re.compile(p, re.I)) for n, p, _ in BANDS]
SEARCHES = [(n, q) for n, _, q in BANDS if q]

NOT_METALLICA = re.compile(r"(maglia|tunica|gonna|abito|vestito|camicetta|blusa|canotta|giacca|chaqueta|falda|"
                           r"vestido|borsa)\s+(\w+\s+)?metallica|metallica\s+(oro|argento|dorada|plateada|silver|"
                           r"gold)|lurex|lam[ée]\b|paillettes", re.I)

# Era signals, read off the title + brand/tag. Explicit 4-digit years win; soft signals only decide
# when no explicit decade year is present.
YR90 = re.compile(r"\b199\d\b")
YR00 = re.compile(r"\b200\d\b")
YR80 = re.compile(r"\b198\d\b")
S90 = re.compile(r"(?<!\d)'?90'?s\b|\bnineties\b|single[ -]?stitch|\b(giant|brockum|winterland|screen ?stars)\b", re.I)
S00 = re.compile(r"(?<!\d)'?00'?s\b|\by2k\b|\b2000s\b|\bnoughties\b|early 2000", re.I)
S80 = re.compile(r"(?<!\d)'?80'?s\b|\beighties\b", re.I)
VINT = re.compile(r"\bvintage\b|\bvtg\b|\bretro\b|\bbootleg\b|\bdeadstock\b|\bnos\b|\bog\b", re.I)
SIG = re.compile(r"\b199\d\b|\b198\d\b|\b200\d\b|'?[890]0'?s\b|single[ -]?stitch|giant|brockum|winterland|"
                 r"screen ?stars|y2k|vintage|vtg|retro|bootleg|deadstock|nineties|eighties", re.I)
GARMENT = re.compile(r"long ?sleeve|longsleeve|\bl/?s\b|hoodie|sweat ?shirt|crew ?neck|\btee\b|t[- ]?shirt|jersey|"
                     r"jacket|flannel|cap\b|beanie|\bhat\b", re.I)


def era_of(text):
    """Return '90s', '00s', 'unsure', or None (drop). Explicit decade years take priority; an 80s
    signal routes to Unsure (vintage but not 90s/00s)."""
    y90, y00, y80 = YR90.search(text), YR00.search(text), YR80.search(text)
    if y90 or y00 or y80:                       # an explicit 4-digit year is the strongest tell
        if y90 and not y00:
            return "90s"
        if y00 and not y90:
            return "00s"
        return "unsure"                         # both decades, or an 80s year
    s90, s00, s80 = S90.search(text), S00.search(text), S80.search(text)
    if s80:                                      # "80s" / single stitch 80s -> vintage, not 90s/00s
        return "unsure"
    if s90 and not s00:
        return "90s"
    if s00 and not s90:
        return "00s"
    if s90 and s00:
        return "unsure"
    if VINT.search(text):
        return "unsure"
    return None


def notes_of(text):
    out = []
    g = GARMENT.search(text)
    if g:
        out.append(g.group(0).lower().replace("t shirt", "tee").replace("t-shirt", "tee"))
    sigs = [m.group(0).lower() for m in SIG.finditer(text)]
    out += list(dict.fromkeys(sigs))[:3]
    return out


def bands_of(text):
    return [n for n, rx in BAND_RE if rx.search(text) and not (n == "Metallica" and NOT_METALLICA.search(text))]


def rows(files=None):
    files = files or FILES
    out, seen = [], set()
    for r in A.vinted(files):
        text = f"{r['title']} {r.get('brand', '')}"
        if r["url"] in seen or r["usd"] > 50000 or A.junk(text, r.get("brand", "")):
            continue
        bands = bands_of(text)
        if not bands:
            continue
        era = era_of(text)
        if era is None:
            continue
        seen.add(r["url"])
        notes = notes_of(text)
        for band in dict.fromkeys(bands):
            out.append({**r, "kind": band, "level": era, "notes": notes})
    out.sort(key=lambda r: -r["usd"])
    return out


SUB = ("Vintage band listings sitting on <b>Vinted US</b> right now (vinted.com only), read Dec 28, 2026. These are not "
       "limited to the last day — it is what is on the site. Every band you have named is searched, and only listings "
       "that show a vintage or decade sign are kept; plain modern ones are left out. Use the <b>era menu</b> to switch "
       "between <b style=\"color:var(--strong)\">90s</b>, <b style=\"color:var(--maybe)\">00s</b>, and "
       "<b>Unsure</b> (says vintage/retro or an old tag but no clear decade — your call). Tabs across the top are the "
       "bands. The line under each listing gives the garment and the sign I read (a 199x/200x date, '90s/'00s, single "
       "stitch, a Giant/Brockum/Winterland tag, vintage/bootleg). Nothing is removed for looking fake — you decide. "
       "Prices are the seller's price in USD before fees. Tap a photo to open the listing.")


def main(data=None):
    data = rows() if data is None else data
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uniq = [dict(r) for r in {r["url"]: r for r in data}.values()]
    sprites.build(uniq, OUT / "photos", prefix="vu")
    sp = {r["url"]: r["sprite"] for r in uniq if r.get("sprite")}
    for r in data:
        r.pop("image", None)
        if r["url"] in sp:
            r["sprite"] = sp[r["url"]]
    data = [r for r in data if r.get("sprite")] + [r for r in data if not r.get("sprite")]
    counts = Counter(r["kind"] for r in data)
    kinds = [k for k, _ in counts.most_common()]
    head = "Vinted US only · vintage / 90s / 00s · your whole band list"
    page = Path(__file__).with_name("list_page_eras.html").read_text()
    page = (page.replace("__TITLE__", "Vinted US — vintage band shirts")
            .replace("__HEAD__", json.dumps(head))
            .replace("__SUB__", json.dumps(SUB))
            .replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", '</title><meta name="claude:search" content="Vinted US vintage 90s 00s band '
                        'shirts: Nirvana, Pearl Jam, Soundgarden, Alice in Chains, Green Day, Slayer, Sepultura, '
                        'Nine Inch Nails and more">', 1)
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    d = main()
    print("TOTAL", len({r["url"] for r in d}), "rows", len(d))
    print("era:", Counter(r["level"] for r in d).most_common())
    print("bands:", Counter(r["kind"] for r in d).most_common())

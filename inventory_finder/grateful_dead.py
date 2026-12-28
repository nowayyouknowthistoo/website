"""Grateful Dead on Vinted US (vinted.com), under $60, 70s / 80s / 90s and everything between.

Pulls the whole Dead universe: tie dye, parking-lot / bootleg art tees, Calvin & Hobbes parodies,
lyric-quote shirts ("Sunshine Daydream", "Althea", "Truckin'"...), Steal Your Face / dancing
bears, Jerry Garcia. Tabs are the TYPE of shirt (lot tees up front, since you like those); the era
menu is 70s / 80s / 90s / Undated. Only clearly modern items (Dead & Company era, 2000s dates) are
dropped — undated parking-lot art is kept under "Undated", because that stuff rarely carries a year.

Input : data/crawl_gd/*.txt   Output: output/grateful_dead/
Usage : python -m inventory_finder.grateful_dead
"""
import glob
import json
import re
from collections import Counter
from pathlib import Path

from . import bands_all_page as A
from . import sprites

OUT = Path("output/grateful_dead")
FILES = sorted(glob.glob("data/crawl_gd/*.txt"))
MAXUSD = 60

# Is this a Grateful Dead item at all?
GD_POS = re.compile(r"grateful ?dead|dead ?head|steal your face|jerry ?garcia|dancing bear|"
                    r"sunshine daydream|terrapin|europe ?'?72|skull (and|&) rose|china cat|"
                    r"\btruckin'?\b|casey jones|friend of the devil|box of rain|fire on the mountain|"
                    r"eyes of the world|scarlet begonia|touch of grey|uncle john'?s band|\bst\.? stephen\b|"
                    r"\bgd\b|\bgdtrfb\b|\bjgb\b", re.I)
# "dead" on its own only counts with Dead-ish art/lyric context nearby.
GD_CTX = re.compile(r"\bdead\b", re.I)
GD_CTX2 = re.compile(r"tie ?dye|tie-dye|\bbear\b|\blot\b|parking lot|skeleton|lightning bolt|13 ?point|"
                     r"roses|calvin|hobbes|bertha|\bbolt\b", re.I)
GD_NO = re.compile(r"dead kennedys|walking dead|day of the dead|grateful ?dead ?kennedys|dead or alive|"
                   r"dreadlock|\bdread\b|dead ?pool|deadpool|dead ?mau|evil dead|dead ?inside|drop ?dead|"
                   r"dead ?boys|dead ?milkmen|\bdead ?can dance\b|"
                   r"jerry garcia collection|\bj\.? ?garcia collection\b", re.I)
# Clearly modern -> drop even if it's Dead.
MODERN = re.compile(r"\b20[0-2]\d\b|dead ?(and|&) ?company|dead ?and ?co\b|dead ?& ?co\b|fare thee well|"
                    r"\bjohn mayer\b|\bshakedown 20|\bd&c\b|dead forever|sphere 202", re.I)

# Cartoon parking-lot bootlegs: the art is a cartoon character done Deadhead-style. These often DON'T
# say "grateful dead", so they are inferred from the character PLUS a bootleg / tie-dye / vintage sign.
CARTOON = re.compile(r"\bsnoopy\b|\bpeanuts\b|charlie brown|woodstock the|\bmickey mouse\b|\bminnie mouse\b|"
                     r"\bmickey\b|cat in the hat|dr\.? ?seuss|\bgrinch\b|\blorax\b|\bgarfield\b|\bodie\b|"
                     r"bart simpson|\bsimpsons\b|\btaz\b|tasmanian devil|looney tunes|bugs bunny|\btweety\b|"
                     r"sylvester|betty boop|felix the cat|\bpopeye\b|scooby|flintstones|winnie the pooh|"
                     r"\btigger\b|\beeyore\b|\bsmurf|\belmo\b|cookie monster|sesame street|ren (and|&) stimpy|"
                     r"\bbeavis\b|butt-?head|pink panther|curious george|\bopus\b|bloom county|\bpluto\b|"
                     r"\bgoofy\b|donald duck|tom (and|&) jerry|woody woodpecker|"
                     # wider set
                     r"care bears?|my little pony|\bmlp\b|\brugrats\b|\bmuppets?\b|\bkermit\b|miss piggy|"
                     r"powerpuff|animaniacs|tiny toons|south park|\bcartman\b|dexter'?s lab|"
                     r"courage the cowardly|\brocko\b|speedy gonzales|marvin the martian|yosemite sam|"
                     r"elmer fudd|road ?runner|wile e|\bdroopy\b|\bunderdog\b|mighty mouse|snagglepuss|"
                     r"yogi bear|boo ?boo|huckleberry hound|he-?man|thundercats|\btmnt\b|ninja turtles|"
                     r"strawberry shortcake|rainbow brite|holly hobbie|raggedy ann|where'?s waldo|\bwaldo\b|"
                     r"\bpebbles\b|fred flintstone|scooby ?doo|\bdaffy\b|porky pig|foghorn leghorn|"
                     r"\bbabar\b|\bziggy\b|\bgumby\b|\bpokey\b|rocky (and|&) bullwinkle|\bspeed racer\b|"
                     r"\bastro boy\b|\bpopples\b|\bgremlins?\b|\bet\b phone|cabbage patch", re.I)
# A cartoon only counts as a Dead *lot* shirt when the listing ties it to the Dead / the lot scene.
# These are the white single-stitch parking-lot bootlegs, NOT generic licensed tie-dye cartoon tees —
# so a plain "Snoopy tie dye" is NOT enough; it needs a Dead/parking-lot/bootleg sign.
DEADLOT_SIG = re.compile(r"grateful ?dead|dead ?head|steal your face|jerry ?garcia|dancing bear|"
                         r"sunshine daydream|\bbertha\b|parking lot|\blot tee|\blot shirt|\bbootleg\b|"
                         r"\bgd\b|skull (and|&) rose|lightning bolt|13 ?point|\bterrapin\b|"
                         r"\bdead\b(?=.{0,40}(lot|bootleg|tour|band|single ?stitch|parking))", re.I)
CARTOON_NO = re.compile(r"\bdisney ?store\b|\bdisneyland\b|\bdisney world\b|disney parks|\bofficial\b|"
                        r"\blicensed\b|\bnwt\b|brand ?new|\bprimark\b|\bzara\b|\bh&m\b|\bshein\b|"
                        r"spirit (jersey|shirt)|civil regime", re.I)


def is_cartoon(text):
    return bool(CARTOON.search(text) and DEADLOT_SIG.search(text) and not CARTOON_NO.search(text))


# Shirt TYPE (one per item, by this priority — the lot/quote/calvin kinds come first on purpose).
KIND_RULES = [
    ("Calvin & Hobbes", re.compile(r"calvin|hobbes", re.I)),
    ("Lyric / quote tee", re.compile(r"sunshine daydream|\balthea\b|\btruckin'?\b|ripple|china cat|"
        r"friend of the devil|casey jones|box of rain|fire on the mountain|eyes of the world|"
        r"scarlet begonia|touch of grey|uncle john|st\.? stephen|sugar magnolia|"
        r"not fade away|brokedown|row jimmy|he'?s gone|stella blue|franklin'?s tower|"
        r"once in a while you get shown the light|quote", re.I)),
    ("Parking lot / bootleg art", re.compile(r"parking lot|\blot tee|\blot shirt|\blot\b|bootleg|"
        r"single ?stitch|art tee|homemade|\bdelta\b", re.I)),
    ("Tie dye", re.compile(r"tie ?dye|tie-dye|tiedye", re.I)),
    ("Steal Your Face / bears", re.compile(r"steal your face|\bsyf\b|dancing bear|\bbears?\b|"
        r"lightning bolt|skull (and|&) rose|13 ?point|skeleton|bertha", re.I)),
    ("Jerry Garcia", re.compile(r"jerry ?garcia|\bjgb\b|garcia band", re.I)),
]

Y70 = re.compile(r"\b197\d\b|(?<!\d)'?70'?s\b|\bseventies\b")
Y80 = re.compile(r"\b198\d\b|(?<!\d)'?80'?s\b|\beighties\b")
Y90 = re.compile(r"\b199\d\b|(?<!\d)'?90'?s\b|\bnineties\b")
SOFT90 = re.compile(r"single ?stitch|\b(brockum|winterland|liquid blue|anvil)\b", re.I)
VINT = re.compile(r"\bvintage\b|\bvtg\b|\bretro\b|\bbootleg\b|\bdeadstock\b|parking lot|tie ?dye|"
                  r"\bdelta\b|\bhanes\b|\bfruit of the loom\b|calvin|single ?stitch", re.I)
SIG = re.compile(r"\b19[789]\d\b|'?[789]0'?s\b|single ?stitch|parking lot|\blot\b|bootleg|tie ?dye|"
                 r"\bdelta\b|vintage|vtg|deadstock|brockum|winterland|liquid blue", re.I)
GARMENT = re.compile(r"long ?sleeve|longsleeve|\bl/?s\b|hoodie|sweat ?shirt|crew ?neck|\btee\b|"
                     r"t[- ]?shirt|tank|jersey", re.I)


def is_gd(text):
    if GD_NO.search(text):
        return False
    if GD_POS.search(text):
        return True
    return bool(GD_CTX.search(text) and GD_CTX2.search(text))


def kind_of(text):
    for name, rx in KIND_RULES:
        if rx.search(text):
            return name
    return "Grateful Dead (other)"


def era_of(text):
    y70, y80, y90 = Y70.search(text), Y80.search(text), Y90.search(text)
    hits = [b for b, y in (("70s", y70), ("80s", y80), ("90s", y90)) if y]
    if len(hits) == 1:
        return hits[0]
    if len(hits) > 1:
        return "unsure"
    if SOFT90.search(text):
        return "90s"
    if VINT.search(text):
        return "unsure"
    return "unsure"   # Dead items with no signal still belong (parking-lot art is rarely dated)


def notes_of(text):
    out = []
    g = GARMENT.search(text)
    if g:
        out.append(g.group(0).lower().replace("t shirt", "tee").replace("t-shirt", "tee"))
    out += list(dict.fromkeys(m.group(0).lower() for m in SIG.finditer(text)))[:3]
    return out


def rows(files=None):
    files = files or FILES
    out, seen = [], set()
    for r in A.vinted(files):
        text = f"{r['title']} {r.get('brand', '')}"
        if r["url"] in seen or r["usd"] > MAXUSD or r["usd"] <= 0:
            continue
        gd, cartoon = is_gd(text), is_cartoon(text)
        if not (gd or cartoon) or MODERN.search(text) or A.junk(text, r.get("brand", "")):
            continue
        seen.add(r["url"])
        if cartoon and not re.search(r"calvin|hobbes", text, re.I):
            kind = "Cartoon / bootleg art"
        elif cartoon:
            kind = "Calvin & Hobbes"
        else:
            kind = kind_of(text)
        out.append({**r, "kind": kind, "level": era_of(text), "notes": notes_of(text)})
    out.sort(key=lambda r: (-r["usd"]))
    return out


SUB = ("Grateful Dead on <b>Vinted US</b> (vinted.com), <b>under $60</b>, read Dec 28, 2026 — tie dye, "
       "parking-lot / bootleg art, Calvin &amp; Hobbes parodies, lyric-quote tees (Sunshine Daydream, "
       "Althea, Truckin'...), Steal Your Face &amp; dancing bears, Jerry Garcia, and <b>cartoon parking-lot "
       "bootlegs</b> (Snoopy, Mickey, Cat in the Hat and friends done Deadhead-style — these mostly don't "
       "say Grateful Dead, they're read from the art, so treat that tab as my best guess). Tabs across the "
       "top are the <b>type</b> of shirt — the cartoon, lot, quote and Calvin &amp; Hobbes tees are up front. The "
       "<b>era menu</b> is <b style=\"color:var(--strong)\">70s</b> / <b style=\"color:var(--strong)\">80s</b> "
       "/ <b style=\"color:var(--maybe)\">90s</b> / <b>Undated</b> (no year on the listing — most parking-lot "
       "art lives here; your call on the decade). Only clearly modern items (Dead &amp; Company era, 2000s "
       "dates) are dropped. The line under each listing shows the garment and the sign I read (a 197x/198x/"
       "199x date, single stitch, a Delta/Hanes tag, parking lot, tie dye). Nothing removed for looking fake "
       "— you decide. Prices are the seller's USD price before fees. Tap a photo to open the listing.")


def main(data=None):
    data = rows() if data is None else data
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uniq = [dict(r) for r in {r["url"]: r for r in data}.values()]
    sprites.build(uniq, OUT / "photos", prefix="gd")
    sp = {r["url"]: r["sprite"] for r in uniq if r.get("sprite")}
    for r in data:
        r.pop("image", None)
        if r["url"] in sp:
            r["sprite"] = sp[r["url"]]
    data = [r for r in data if r.get("sprite")] + [r for r in data if not r.get("sprite")]
    counts = Counter(r["kind"] for r in data)
    # keep the lot/quote/calvin kinds first, then the rest by count
    front = ["Cartoon / bootleg art", "Parking lot / bootleg art", "Calvin & Hobbes",
             "Lyric / quote tee", "Tie dye"]
    kinds = [k for k in front if k in counts] + [k for k, _ in counts.most_common() if k not in front]
    head = "Grateful Dead · Vinted US · under $60 · 70s–90s + parking-lot art"
    page = Path(__file__).with_name("list_page_gd.html").read_text()
    page = (page.replace("__TITLE__", "Grateful Dead — Vinted US under $60")
            .replace("__HEAD__", json.dumps(head))
            .replace("__SUB__", json.dumps(SUB))
            .replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", '</title><meta name="claude:search" content="Grateful Dead Vinted US '
                        'under $60 vintage 70s 80s 90s tie dye parking lot bootleg Calvin and Hobbes lyric '
                        'quote Steal Your Face dancing bears Jerry Garcia shirts">', 1)
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    d = main()
    print("TOTAL", len({r["url"] for r in d}), "listings")
    print("era:", Counter(r["level"] for r in d).most_common())
    print("type:", Counter(r["kind"] for r in d).most_common())
    print("price range $", min(r["usd"] for r in d), "-", max(r["usd"] for r in d))

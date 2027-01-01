"""2000s teen pop-culture shirts/merch — US only. Three pages: Movies, Nickelodeon, Disney Channel.

Any vintage shirt/merch (promo, character, graphic, cast/crew) for the movies and TV shows of the
~1998-2009 teen/tween era. US marketplaces only: eBay US, Etsy US, Poshmark US, Mercari US, Depop US,
Vinted US. Tabs = the specific movie/show. Usage: python -m inventory_finder.teen2000s
"""
import glob, json, re
from collections import Counter
from pathlib import Path
from . import sprites

ROWS = "data/teen2000s_rows/*.json"

APPAREL = re.compile(r"shirt|tee|t-?shirt|long ?sleeve|longsleeve|hoodie|sweat|jacket|pullover|"
                     r"\btop\b|fleece|crewneck|crew neck|tank|baby ?tee|ringer", re.I)
# brand/noise that collides with show titles (e.g. the streetwear label "Victorious USA")
NOISE = re.compile(r"victorious ?usa|affliction", re.I)

# Each category: list of (tab label, title regex). A row joins the category if any bucket matches
# AND it is apparel; its tab (kind) = the first bucket matched.
CFG = {
    "movies": {
        "out": "output/teen_movies", "prefix": "tm",
        "title": "2000s teen movies — shirts & merch (US)",
        "head": "2000s teen movies · shirts &amp; merch · US",
        "search": "2000s teen movie shirt merch vintage Amanda Bynes Paris Hilton Lindsay Lohan "
                  "Mean Girls Parent Trap High School Musical eBay Etsy US",
        "sub": ("Shirts &amp; merch from the <b>2000s teen/tween movies</b> — Amanda Bynes, Paris Hilton, "
                "Lindsay Lohan, Hilary Duff and the rest of that era. <b>US marketplaces only</b>. Tabs are "
                "the <b>movie</b>. Any shirt/merch kept — promo, character or graphic; nothing removed for "
                "looking modern. Prices in USD. Tap a photo to open the listing."),
        "buckets": [
            ("Mean Girls", r"mean girls"),
            ("The Parent Trap", r"parent trap"),
            ("Freaky Friday", r"freaky friday"),
            ("A Cinderella Story", r"cinderella story"),
            ("The Princess Diaries", r"princess diaries"),
            ("She's the Man", r"she'?s the man"),
            ("Legally Blonde", r"legally blonde"),
            ("Bring It On", r"bring it on"),
            ("10 Things I Hate About You", r"10 things i hate"),
            ("Bratz", r"\bbratz\b"),
            ("High School Musical", r"high school musical|\bhsm\b"),
            ("Camp Rock", r"camp rock"),
            ("The Cheetah Girls", r"cheetah girls"),
            ("Drama Queen", r"confessions of a teenage drama queen"),
            ("Ella Enchanted", r"ella enchanted"),
            ("Aquamarine", r"aquamarine"),
            ("John Tucker Must Die", r"john tucker"),
            ("She's All That", r"she'?s all that"),
            ("The Lizzie McGuire Movie", r"lizzie mcguire movie"),
            ("Herbie Fully Loaded", r"herbie fully loaded"),
            ("House of Wax", r"house of wax"),
            ("Big Fat Liar", r"big fat liar"),
            ("What a Girl Wants", r"what a girl wants"),
            ("Sydney White", r"sydney white"),
            ("Hairspray (2007)", r"hairspray"),
            ("Material Girls", r"material girls"),
            ("Sleepover", r"\bsleepover\b"),
            ("Nancy Drew", r"nancy drew"),
            ("Amanda Bynes", r"amanda bynes"),
            ("Paris Hilton", r"paris hilton|simple life|hottie (and|&) the nottie"),
        ],
    },
    "nick": {
        "out": "output/teen_nick", "prefix": "tn",
        "title": "2000s Nickelodeon shows — shirts & merch (US)",
        "head": "2000s Nickelodeon · shirts &amp; merch · US",
        "search": "2000s Nickelodeon shirt merch vintage Zoey 101 Drake and Josh iCarly Victorious "
                  "SpongeBob Avatar eBay Etsy US",
        "sub": ("Shirts &amp; merch from <b>2000s Nickelodeon</b> shows. <b>US marketplaces only</b>. Tabs "
                "are the <b>show</b>. Any shirt/merch kept. Prices in USD. Tap a photo to open the listing."),
        "buckets": [
            ("Zoey 101", r"zoey ?101"),
            ("Drake & Josh", r"drake (and|&|'?n'?) ?josh"),
            ("The Amanda Show", r"amanda show"),
            ("All That", r"all that\b(?=.*(nickelodeon|kenan|kel|amanda|\bnick\b))|(?:nickelodeon|nick)\b.*all that"),
            ("Kenan & Kel", r"kenan (and|&) kel"),
            ("Ned's Declassified", r"ned'?s declassified"),
            ("iCarly", r"icarly"),
            ("Victorious", r"victorious"),
            ("Big Time Rush", r"big time rush|\bbtr\b"),
            ("True Jackson VP", r"true jackson"),
            ("Unfabulous", r"unfabulous"),
            ("SpongeBob SquarePants", r"spongebob|sponge bob"),
            ("Avatar: The Last Airbender", r"last airbender|avatar.*airbender"),
            ("Danny Phantom", r"danny phantom"),
            ("The Fairly OddParents", r"fairly ?odd ?parents"),
            ("Jimmy Neutron", r"jimmy neutron"),
            ("As Told by Ginger", r"as told by ginger"),
            ("Rugrats / All Grown Up", r"rugrats|all grown up"),
            ("Romeo!", r"\bromeo!\b"),
        ],
    },
    "disney": {
        "out": "output/teen_disney", "prefix": "td",
        "title": "2000s Disney Channel shows — shirts & merch (US)",
        "head": "2000s Disney Channel · shirts &amp; merch · US",
        "search": "2000s Disney Channel shirt merch vintage Lizzie McGuire That's So Raven Hannah Montana "
                  "Suite Life Zack Cody Wizards of Waverly eBay Etsy US",
        "sub": ("Shirts &amp; merch from <b>2000s Disney Channel</b> shows. <b>US marketplaces only</b>. Tabs "
                "are the <b>show</b>. Any shirt/merch kept. Prices in USD. Tap a photo to open the listing."),
        "buckets": [
            ("Lizzie McGuire", r"lizzie mcguire"),
            ("That's So Raven", r"that'?s so raven"),
            ("The Suite Life", r"suite life|zack (and|&) cody"),
            ("Hannah Montana", r"hannah montana"),
            ("Even Stevens", r"even stevens"),
            ("Kim Possible", r"kim possible"),
            ("Phil of the Future", r"phil of the future"),
            ("Wizards of Waverly Place", r"wizards of waverly"),
            ("Cory in the House", r"cory in the house"),
            ("Sonny with a Chance", r"sonny with a chance"),
            ("The Proud Family", r"proud family"),
            ("JONAS", r"\bjonas\b(?! brothers tour)"),
        ],
    },
}


def _bucket(text, buckets):
    for label, pat in buckets:
        if re.search(pat, text, re.I):
            return label
    return None


def rows_for(cfg):
    out, seen = [], set()
    buckets = cfg["buckets"]
    for f in sorted(glob.glob(ROWS)):
        try:
            data = json.load(open(f))
        except Exception:
            continue
        for r in data:
            url = r.get("url", "")
            text = f"{r.get('title','')} {r.get('alt','')} {r.get('brand','')}"
            if not url or url in seen or not r.get("usd"):
                continue
            if not APPAREL.search(text) or NOISE.search(text):
                continue
            tab = _bucket(text, buckets)
            if not tab:
                continue
            seen.add(url)
            out.append({"title": (r.get("title") or tab).strip(),
                        "brand": r.get("brand", ""), "size": r.get("size", ""),
                        "usd": r["usd"], "local": r.get("local", ""),
                        "image": r.get("image", ""), "src": r.get("src", ""),
                        "where": r.get("where", ""), "url": url,
                        "kind": tab, "level": "all",
                        "notes": [x for x in [r.get("size"), r.get("where"), r.get("src")] if x]})
    out.sort(key=lambda r: -r["usd"])
    return out


def build(cfg):
    data = rows_for(cfg)
    OUT = Path(cfg["out"])
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uniq = [dict(r) for r in {r["url"]: r for r in data}.values()]
    sprites.build(uniq, OUT / "photos", prefix=cfg["prefix"])
    sp = {r["url"]: r["sprite"] for r in uniq if r.get("sprite")}
    for r in data:
        r.pop("image", None)
        if r["url"] in sp:
            r["sprite"] = sp[r["url"]]
    data = [r for r in data if r.get("sprite")]
    # tabs ordered by count
    counts = Counter(r["kind"] for r in data)
    kinds = [k for k, _ in counts.most_common()]
    page = Path("inventory_finder/list_page_eras.html").read_text()
    page = re.sub(r'const ERAS=\[.*?\];', 'const ERAS=[["all","Any"]];', page, count=1)
    page = re.sub(r'const L=\{.*?\}\[r\.level\];', 'const L={}[r.level];', page, count=1)
    page = (page.replace("__TITLE__", cfg["title"])
            .replace("__HEAD__", json.dumps(cfg["head"]))
            .replace("__SUB__", json.dumps(cfg["sub"]))
            .replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", f'</title><meta name="claude:search" content="{cfg["search"]}">', 1)
    (OUT / "index.html").write_text(page)
    return data


def main():
    res = {}
    for key, cfg in CFG.items():
        d = build(cfg)
        res[key] = d
        print(f"[{key}] TOTAL {len({r['url'] for r in d})} | tabs:",
              Counter(r["kind"] for r in d).most_common())
    return res


if __name__ == "__main__":
    main()

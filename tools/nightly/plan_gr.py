"""Plan the next fetch batch for the 15h all-apps crawl (data/crawl24). Prints JSON lists of 10 URLs per call, by kind."""
import glob, json, re, sys
from urllib.parse import quote, quote_plus
sys.path.insert(0, "/home/user/website")
from inventory_finder.vinted_parse import parse

T0 = 1797281400          # Dec 14 20:50 UTC
RATE = 110.5             # Vinted item ids per second
P0 = (11197892050, 1797164314)   # (id, time) from data/crawl18
CUT = 11218405762   # newest Vinted id read Dec 14 20:50 UTC
MAIN = ["nirvana", "kurt cobain", "red hot chili peppers", "soundgarden", "smashing pumpkins"]
OTHER = ["alice in chains", "pearl jam", "mudhoney", "stone temple pilots", "screaming trees", "mother love bone",
         "temple of the dog", "hole courtney love", "L7 band", "babes in toyland", "mad season", "silverchair",
         "tad band", "green river band", "grunge band", "sub pop", "sonic youth", "melvins", "faith no more", "primus",
         "fishbone", "bush band", "candlebox", "veruca salt", "the breeders", "toadies", "tool band", "afghan whigs",
         "local h", "urge overkill", "janes addiction",
         "foo fighters", "lollapalooza", "radiohead", "pixies", "the cure", "rage against the machine", "meat puppets",
         "dinosaur jr", "marilyn manson", "nine inch nails", "freaknik", "lush band", "the sundays", "metallica",
         "morrissey", "the smiths", "the offspring", "helmet band", "dead kennedys", "grateful dead", "cocteau twins",
         "flaming lips", "mercury rev", "butthole surfers", "neutral milk hotel", "spiritualized", "spacemen 3",
         "grandaddy", "built to spill", "modest mouse", "pavement band", "sebadoh", "olivia tremor control",
         "apples in stereo", "mazzy star", "daniel johnston", "vaselines", "jesus lizard", "flipper band",
         "wipers band", "shonen knife", "beastie boys", "beck odelay", "weezer", "fugazi", "bad brains",
         "white zombie", "teenage fanclub", "husker du", "the replacements", "jawbreaker", "minutemen"]
OTHER += ["deftones", "green day", "psychic tv", "oasis band", "wu tang", "pink floyd", "madonna", "sex pistols",
          "ralph steadman", "dr dre", "lemonheads", "bauhaus band", "patti smith", "alanis morissette", "warren zevon",
          "siouxsie", "pj harvey", "cranberries", "pantera", "the strokes", "venom band", "crystal castles", "sepultura",
          "frank kozik", "jesus and mary chain", "black flag", "mosquitohead", "dave grohl", "courtney love"]
TERMS = MAIN + OTHER
SITES = {"de": "EUR", "cz": "CZK", "dk": "DKK", "pt": "EUR", "ie": "EUR", "gr": "EUR", "com.au": "AUD",
         "co.uk": "GBP", "com": "USD"}

def vurl(site, term, page):
    return (f"https://www.vinted.{site}/catalog?search_text={quote_plus(term)}&catalog[]=5&catalog[]=1904"
            f"&currency={SITES[site]}&order=newest_first&page={page}")

def depop(term): return f"https://www.depop.com/search/?q={quote_plus(term)}&sort=newlyListed"
def posh(term, ca=False, page=1):
    return (f"https://poshmark.{'ca' if ca else 'com'}/search?query={quote(term)}&type=listings&sort_by=added_desc"
            + (f"&max_id={page}" if page > 1 else ""))
def merc(term): return f"https://www.mercari.com/search/?keyword={quote(term)}&sortBy=2"

def load():
    got = {}
    for f in glob.glob("/home/user/website/data/crawl24/*.txt"):
        try: d = json.load(open(f))
        except Exception: continue
        for r in d.get("results", []): got[r["url"]] = r.get("text") or ""
        for e in d.get("errors", []):
            if e.get("error") != "timeout": got.setdefault(e["url"], None)
        for u in d.get("stub", []): got.setdefault(u, None)
    return got

def plan():
    got = load()
    want = []
    for t in TERMS:
        p = 1
        while True:
            u = vurl("gr", t, p)
            if u not in got:
                want.append(u); break
            text = got[u]
            if not text: break
            ids = parse(text, "gr")
            if len(ids) < 80 or p >= (10 if t in MAIN else 5 if t in ("metallica", "grateful dead", "pink floyd", "madonna") else 3): break
            p += 1
    return want, got

if __name__ == "__main__":
    want, got = plan()
    print(len(want), "to fetch,", len(got), "have", file=sys.stderr)
    for k in range(0, min(len(want), int(sys.argv[1]) if len(sys.argv) > 1 else 40), 10):
        print(json.dumps(want[k:k+10]))

def purl(term, lo, hi, page):
    u = vurl("gr", term, page)
    return u + (f"&price_from={lo}" if lo else "") + (f"&price_to={hi}" if hi else "")

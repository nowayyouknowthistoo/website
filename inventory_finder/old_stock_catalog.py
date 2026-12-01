"""In-stock shirts from 2008 or earlier at Rockabilia, Old Glory's wholesale side (officialstore.com),
Stylin Online and TV Store Online, built from the stores' own catalog data saved in data/catalogs/.

How each store's shirts are dated:
  Rockabilia     item number at the end of every product address (calibrated against tour years in titles:
                 under ~100,000 = listed by 2008-09). Only the sale collection is used, because everything in it
                 is in stock; most older items outside it are sold out.
  Official Store 5-digit item number in the SKU (Guitar Hero ~38,000, Rock Band ~46,000, Jonas Brothers ~45,700,
                 Lady Gaga ~49,000, Bieber / One Direction 65,000+): under 45,000 = 2008 or earlier.
  Stylin Online  no dated numbers, so by what the shirt is (licenses that peaked by 2008: Guitar Hero, Avatar,
                 Napoleon Dynamite…), a year in the title, or 2000s makers (Changes) on old cuts (sheer / baby tee).
  TV Store       product names only (from its sitemap): same license matching. Mostly printed on demand now.

  python3 -m inventory_finder.old_stock_catalog   # writes output/old_stock/old_stock_2008.html + .csv
"""
import csv
import glob
import json
import re
from pathlib import Path

from .shopify_pages import products

DATA = Path("data/catalogs")
OUT = Path("output/old_stock")

# Licenses whose run or peak was 2008 or earlier, so a shirt for them is likely a design from then.
ERA = [
    # games
    (r"guitar hero", 2006, "games"), (r"(?<!pilgrim )(?<!world )\brock band\b(?! pic)(?!.*pilgrim)", 2007, "games"), (r"halo 2\b|halo 3\b", 2007, "games"),
    (r"gears of war", 2006, "games"), (r"bioshock", 2007, "games"), (r"\bportal\b.*(cake|aperture)|aperture science", 2007, "games"),
    (r"world of warcraft(?!.*(mop|pandaria|legion|cataclysm|warlords|shadowlands|dragonflight|battle for azeroth|bfa))", 2004, "games"), (r"metal gear solid 4", 2008, "games"), (r"super smash bros\.? brawl", 2008, "games"),
    (r"mario kart wii|wii sports", 2008, "games"), (r"\bdance dance revolution\b|\bddr\b", 2004, "games"),
    # cartoons / anime
    (r"avatar.{0,20}(airbender|aang|appa|momo|zuko|toph|katara|sokka)|last airbender", 2005, "cartoons"),
    (r"invader zim|\bgir\b", 2001, "cartoons"), (r"aqua teen|meatwad|master shake|frylock|mooninite", 2000, "cartoons"),
    (r"sealab", 2000, "cartoons"), (r"harvey birdman", 2000, "cartoons"), (r"space ghost", 1994, "cartoons"),
    (r"venture bro", 2004, "cartoons"), (r"metalocalypse|dethklok", 2006, "cartoons"), (r"squidbillies", 2005, "cartoons"),
    (r"foster'?s home", 2004, "cartoons"), (r"samurai jack", 2001, "cartoons"), (r"powerpuff", 1998, "cartoons"),
    (r"dexter'?s lab", 1996, "cartoons"), (r"ed,? edd", 1999, "cartoons"), (r"courage the cowardly", 1999, "cartoons"),
    (r"fairly odd ?parents", 2001, "cartoons"), (r"jimmy neutron", 2002, "cartoons"), (r"kim possible", 2002, "cartoons"),
    (r"teen titans(?! go)", 2003, "cartoons"), (r"happy tree friends", 2000, "cartoons"), (r"ren (and|&) stimpy", 1991, "cartoons"),
    (r"rocko'?s modern", 1993, "cartoons"), (r"hey arnold", 1996, "cartoons"), (r"rugrats", 1991, "cartoons"),
    (r"beavis", 1993, "cartoons"), (r"daria\b", 1997, "cartoons"), (r"king of the hill", 1997, "cartoons"),
    (r"emily the strange", 1993, "cartoons"), (r"happy bunny", 2001, "cartoons"), (r"\bdomo\b", 2003, "cartoons"),
    (r"uglydoll", 2001, "cartoons"), (r"tokidoki", 2005, "cartoons"), (r"paul frank|julius the monkey", 1997, "cartoons"),
    (r"samurai 7", 2004, "cartoons"), (r"fruits basket", 2001, "cartoons"), (r"hellsing", 2001, "cartoons"),
    (r"death note", 2006, "cartoons"), (r"fullmetal|full metal alchemist", 2003, "cartoons"), (r"\bbleach\b(?! wash)", 2004, "cartoons"),
    (r"inu ?yasha", 2000, "cartoons"), (r"cowboy bebop", 1998, "cartoons"), (r"trigun", 1998, "cartoons"),
    (r"neon genesis|evangelion", 1995, "cartoons"), (r"haruhi", 2006, "cartoons"), (r"ouran", 2006, "cartoons"),
    (r"lucky star", 2007, "cartoons"), (r"gurren lagann", 2007, "cartoons"), (r"hero 108", 2008, "cartoons"),
    (r"mashimaro", 2000, "cartoons"), (r"chowder\b", 2007, "cartoons"), (r"flapjack", 2008, "cartoons"),
    # TV
    (r"napoleon dynamite|vote for pedro", 2004, "tv"), (r"anchorman|ron burgundy", 2004, "tv"), (r"borat", 2006, "tv"),
    (r"superbad|mclovin", 2007, "tv"), (r"talladega", 2006, "tv"), (r"\bdodgeball\b|average joe'?s", 2004, "tv"),
    (r"\bjuno\b", 2007, "tv"), (r"old school\b|frank the tank", 2003, "tv"), (r"wedding crashers", 2005, "tv"),
    (r"40 year old virgin|40-year-old virgin", 2005, "tv"), (r"knocked up", 2007, "tv"), (r"step brothers|prestige worldwide|boats (and|n) hoes", 2008, "tv"),
    (r"tropic thunder", 2008, "tv"), (r"pineapple express", 2008, "tv"), (r"forgetting sarah", 2008, "tv"),
    (r"office space|initech|tps report", 1999, "tv"), (r"big lebowski|the dude abides", 1998, "tv"), (r"zoolander", 2001, "tv"),
    (r"reno 911", 2003, "tv"), (r"chappelle", 2003, "tv"), (r"arrested development|bluth", 2003, "tv"),
    (r"\bheroes\b.*(nbc|hiro|save the cheerleader)|save the cheerleader", 2006, "tv"), (r"\blost\b.*(dharma|oceanic|hurley)|dharma initiative|oceanic airlines", 2004, "tv"),
    (r"battlestar|cylon", 2004, "tv"), (r"firefly|serenity|browncoat", 2002, "tv"), (r"dr\.? horrible", 2008, "tv"),
    (r"\bthe o\.?c\.?\b|chrismukkah", 2003, "tv"), (r"gilmore", 2000, "tv"), (r"veronica mars", 2004, "tv"),
    (r"pirates of the caribbean|jack sparrow", 2003, "tv"), (r"spider-?man 3\b", 2007, "tv"), (r"transformers.*(2007|movie)", 2007, "tv"),
    (r"iron man.*(2008|movie|stark industries)", 2008, "tv"), (r"why so serious|dark knight.*(2008|movie|joker|heath)", 2008, "tv"), (r"speed racer", 2008, "tv"),
    (r"cloverfield", 2008, "tv"), (r"hellboy", 2004, "tv"), (r"\b300\b.*(spartan|movie|sparta)|this is sparta", 2006, "tv"),
    (r"kung fu panda(?! 2| 3)", 2008, "tv"), (r"wall-?e\b", 2008, "tv"), (r"ratatouille", 2007, "tv"), (r"cars\b.*(lightning mcqueen|2006)", 2006, "tv"),
    (r"hannah montana", 2006, "tv"), (r"high school musical", 2006, "tv"), (r"jonas brothers", 2007, "tv"), (r"twilight.*(new moon|edward|bella|jacob|cullen|saga|forks)", 2008, "tv"),
    (r"camp rock", 2008, "tv"), (r"icarly", 2007, "tv"), (r"drake (and|&) josh", 2004, "tv"), (r"zoey 101", 2005, "tv"),
    (r"that'?s so raven", 2003, "tv"), (r"lizzie mcguire", 2001, "tv"), (r"degrassi", 2001, "tv"), (r"one tree hill", 2003, "tv"),
    (r"the hills\b|laguna beach", 2004, "tv"), (r"jackass", 2000, "tv"), (r"viva la bam|\bcky\b", 2003, "tv"),
    (r"wwe.*(attitude|ruthless|cena 2005)|\bnwo\b|\bwcw\b|\becw\b", 1998, "tv"),
]

MUSIC_TAGS = {"music", "Classic Rock", "Rock", "Metal", "Rap/Hip Hop", "Pop", "Punk", "Country", "Alternative", "Bands", "Hard Rock",
              "Modern Rock", "Pop/Top 40", "Fender", "Artists", "Reggae", "R&B/Soul", "Jazz/Blues", "Hippie"}
CARTOON_TAGS = {"Cartoons", "Super Heroes", "Mickey Mouse", "Batman", "Family Guy", "Comic Strips", "Peanuts", "Popeye",
                "Flintstones", "Looney Tunes", "Green Lantern", "Superman", "Spider-Man", "Simpsons", "SpongeBob", "Anime"}
TV_TAGS = {"TV Shows", "Movies", "Famous Faces", "Books/Novels"}
SHIRT = re.compile(r"t[- ]?shirt|tee\b|long ?sleeve|tank|raglan|ringer|jersey|baby ?doll|junior|tissue|girlie|\btop\b", re.I)
NOT_SHIRT = re.compile(r"hoodie|sweatshirt|hat\b|cap\b|beanie|patch|poster|mug|sticker|pin\b|flag|tapestry|socks|pajama|lounge|"
                       r"bag\b|wallet|keychain|blanket|ornament|costume|mask|button|lanyard|buckle|onesie|bodysuit|youth|kids|toddler|"
                       r"children|infant|juvenile|dress|pants|shorts|skirt|sweater|cardigan|jacket|scarf|leggings", re.I)
BANDS = re.compile(r"metallica|nirvana|pearl jam|soundgarden|alice in chains|smashing pumpkins|green day|blink|weezer|radiohead|"
                   r"red hot chili|rhcp|foo fighters|nine inch nails|marilyn manson|korn|slipknot|tool\b|deftones|linkin park|"
                   r"system of a down|rage against|beastie boys|wu-?tang|tupac|2pac|biggie|notorious|dr\.? dre|snoop|eminem|"
                   r"run[- ]dmc|public enemy|n\.?w\.?a|ice cube|cypress hill|grateful dead|pink floyd|led zeppelin|beatles|"
                   r"rolling stones|the who\b|doors|jimi hendrix|ac/?dc|iron maiden|judas priest|black sabbath|ozzy|motley crue|"
                   r"guns n|kiss\b|ramones|sex pistols|clash\b|misfits|bad religion|nofx|rancid|offspring|sublime|311\b|"
                   r"the cure|depeche|smiths|morrissey|joy division|new order|bauhaus|siouxsie|fall out boy|my chemical|"
                   r"panic at|paramore|avenged sevenfold|slayer|megadeth|pantera|anthrax|danzig|white zombie|rob zombie|"
                   r"bob marley|johnny cash|elvis|queen\b|bowie|prince\b|madonna|michael jackson|journey|aerosmith|"
                   r"van halen|def leppard|bon jovi|rush\b|yes\b|genesis|fleetwood|eagles\b|lynyrd|zz top|creed\b|"
                   r"disturbed|godsmack|staind|limp bizkit|papa roach|incubus|killers\b|strokes|white stripes|"
                   r"arctic monkeys|oasis|blur\b|coldplay|muse\b|jack johnson|dave matthews|phish|widespread|"
                   r"band\b|tour\b|concert|album", re.I)


def load(pattern):
    seen = {}
    for f in sorted(glob.glob(str(DATA / pattern))):
        for r in json.load(open(f))["results"]:
            for p in products(r) or []:
                seen[p["id"]] = p
    return list(seen.values())


def era_match(text):
    t = text.lower()
    hits = [(y, kind, pat) for pat, y, kind in ERA if re.search(pat, t)]
    return min(hits) if hits else None


def year_in(text):
    ys = [int(y) for y in re.findall(r"(?<![\d$])(19[6-9]\d|200[0-8])(?!\d)", text)]
    return min(ys) if ys else None


def in_stock(p):
    sizes = [v.get("option1") or v.get("title") for v in p["variants"] if v.get("available")]
    return sizes


def img(p):
    ims = p.get("images") or []
    return ims[0]["src"] if ims and isinstance(ims[0], dict) else ""


def row(store, url, title, price, sizes, kind, evidence, strength, image="", sku=""):
    return {"store": store, "url": url, "title": title, "price": price, "sizes": ", ".join(s for s in sizes if s),
            "kind": kind, "evidence": evidence, "strength": strength, "image": image, "sku": sku}


def kind_of(text, tags=()):
    tagset = set(tags)
    if tagset & MUSIC_TAGS or BANDS.search(text):
        return "music"
    return "other"


ACCESSORY = re.compile(r"wallet|\bbelt\b|buckle|wristband|patch\b|\bpins?\b|keychain|key chain|lanyard|bandana|beanie|\bcap\b|hat\b", re.I)


def is_accessory(text):
    return bool(ACCESSORY.search(text)) and not SHIRT.search(text)


def rockabilia():
    out = []
    # Sale section plus every band collection that carries old-numbered stock (rocka_bands.py), deduplicated by id.
    prods = {p["id"]: p for p in load("rockabiliasale_*.json") + load("rockaband/*.json")}
    for p in prods.values():
        m = re.search(r"-(\d+)$", p["handle"])
        sizes = in_stock(p)
        text = p["product_type"] + " " + p["title"]
        acc = is_accessory(text)
        if not m or not sizes or (not acc and (not SHIRT.search(text) or NOT_SHIRT.search(text))):
            continue
        n = int(m.group(1))
        if n < 1000:  # handles like "...-t-shirt-1" are duplicates, not item numbers
            continue
        tags = p.get("tags") or []
        # Supplier code 474 is a 2000s closeout buyout Rockabilia listed in 2019-2020 under new item numbers; the user
        # confirmed shirts from it as 2005 (Mushroomhead #416450) and 2006 (Tupac #417830, #413858).
        lot474 = "474" in tags
        if n >= 110000 and not lot474:
            continue
        kind = "music" if "music" in tags else ("tv" if "movietv" in tags else kind_of(p["title"], tags))
        e = era_match(p["title"])
        if kind == "tv" and e:
            kind = e[1]
        if acc:
            kind = "accessories"
        strength = "dated" if n < 100000 or lot474 else "borderline"
        if lot474 and n >= 110000:
            ev = f"Rockabilia item #{n}, from the 2000s closeout lot (supplier code 474) that the 2005 Mushroomhead and 2006 Tupac shirts came from"
        else:
            ev = f"Rockabilia item #{n} ({'listed by about 2008' if n < 95000 else 'listed about 2008-09' if n < 100000 else 'listed about 2009-10'})"
        y = year_in(p["title"] + " " + (p.get("body_html") or ""))
        if y:
            ev += f"; says {y}"
        # Every size up to 4X/5X in stock at one price is how Rockabilia's print-to-order items look; leftover stock
        # has broken size runs. Keep them, but don't call them old stock.
        if re.search(r"\b[45]X", sizes if isinstance(sizes, str) else ", ".join(sizes)) and len(sizes if isinstance(sizes, list) else sizes.split(",")) >= 6:
            strength = "unsure"
            ev += "; full S-5X size run, so probably printed to order now (old design, new print)"
        price = float(p["variants"][0]["price"])
        avail_prices = [float(v["price"]) for v in p["variants"] if v.get("available")]
        out.append(row("Rockabilia", f"https://rockabilia.com/products/{p['handle']}", p["title"], min(avail_prices or [price]),
                       sizes, kind, ev, strength, img(p), str(n)))
    return out


def officialstore():
    out = []
    for p in load("officialstore_*.json"):
        sizes = in_stock(p)
        text = p["product_type"] + " " + p["title"]
        acc = is_accessory(text)
        if not sizes or (not acc and (not SHIRT.search(text) or NOT_SHIRT.search(text))):
            continue
        m = re.match(r"(\d+)", p["variants"][0].get("sku") or "")
        n = int(m.group(1)) if m else None
        e = era_match(p["title"])
        y = year_in(p["title"])
        tags = p.get("tags") or []
        kind = kind_of(p["title"], tags)
        if e and kind != "music":
            kind = e[1]
        elif kind != "music":
            kind = ("cartoons" if CARTOON_TAGS & set(tags) else "tv" if TV_TAGS & set(tags)
                    else "games" if {"Video Games", "Games & Toys"} & set(tags) else "other")
        if acc:
            kind = "accessories"
        if n and n < 45000:
            strength, ev = "dated", f"Old Glory item #{n} (under 45,000 = 2008 or earlier)"
        elif n and n < 50000:
            strength, ev = "borderline", f"Old Glory item #{n} (45,000-50,000 = about 2008-09)"
        elif e or y:
            strength, ev = "unsure", f"item #{n} is later, but the design is for {'a ' + str(e[0]) + ' license' if e else str(y)}"
        else:
            continue
        if e and strength != "unsure":
            ev += f"; license from {e[0]}"
        price = min(float(v["price"]) for v in p["variants"] if v.get("available"))
        out.append(row("Official Store (Old Glory wholesale)", f"https://officialstore.com/products/{p['handle']}", p["title"],
                       price, sizes, kind, ev, strength, img(p), str(n or "")))
    return out


OLD_MAKERS = {"Changes": "Changes (a 2000s licensed-tee maker)", "Freeze": "Freeze", "Junk Food": "Junk Food",
              "Headline": "Headline", "Signatures": "Signatures Network"}


def stylin():
    out = []
    for p in load("stylinonline_*.json"):
        # Stylin's catalog feed marks nearly everything unavailable even when the page sells it, so stock isn't
        # filtered here; sizes are left blank and the card says to check the page.
        sizes = []
        text = p["product_type"] + " " + p["title"]
        if not SHIRT.search(text) or NOT_SHIRT.search(text):
            continue
        e = era_match(p["title"])
        y = year_in(p["title"])
        vendor = p.get("vendor") or ""
        old_cut = p["product_type"] in ("T-Shirt Sheer", "Baby Tee")
        kind = kind_of(p["title"])
        if e:
            strength, ev = "license", f"{e[1]} license from {e[0]}"
            kind = kind if kind == "music" else e[1]
        elif y:
            strength, ev = "license", f"title says {y}"
        elif vendor in OLD_MAKERS and old_cut:
            strength, ev = "unsure", f"made by {OLD_MAKERS[vendor]}, {p['product_type'].lower()} cut common in the 2000s"
        elif vendor in OLD_MAKERS and kind == "music":
            strength, ev = "unsure", f"band tee made by {OLD_MAKERS[vendor]}"
        else:
            continue
        ev += f" · maker: {vendor}" if vendor and "made by" not in ev else ""
        price = min(float(v["price"]) for v in p["variants"])
        ev += " · stock: check the page"
        out.append(row("Stylin Online", f"https://stylinonline.com/products/{p['handle']}", p["title"], price, sizes, kind,
                       ev, strength, img(p)))
    return out


def tvstore():
    out = []
    for f in glob.glob(str(DATA / "sitemaps" / "tvstore.json")):
        for r in json.load(open(f))["results"]:
            for h in re.findall(r"/products/(\S+)", r["text"]):
                t = h.replace("-", " ")
                if not SHIRT.search(t) or NOT_SHIRT.search(t):
                    continue
                e = era_match(t)
                if not e:
                    continue
                kind = "music" if BANDS.search(t) and e[1] == "tv" else e[1]
                out.append(row("TV Store Online", f"https://www.tvstoreonline.com/products/{h}", t.title(), None, [], kind,
                               f"{e[1]} license from {e[0]}; mostly printed to order now, so likely a new print of an old design",
                               "license"))
    return out


OTHER_STORES = {"edeadshop.com": "eDeadShop", "hippieshop.com": "Hippie Shop", "rockmerchuniverse.com": "Rock Merch Universe",
                "cool-shirts.com": "Dharma Rose (closing)", "merchconnectioninc.com": "Merch Connection",
                "angryyoungandpoor.com": "Angry Young and Poor", "smartpunk.com": "SmartPunk", "merchnow.com": "MerchNow",
                "indiemerchstore.com": "IndieMerchstore", "rodehawg.co.uk": "Rodehawg (UK)",
                "vintagemerch.com": "Vintage Merch", "thecaptainsvintage.com": "The Captain's Vintage",
                "highlandthrowbacks.com": "Highland Throwbacks", "prettyillvintage.com": "Pretty iLL Vintage",
                "blackshagvintage.com": "Black Shag Vintage", "twovaultvintage.com": "Twovault (EU)",
                "unsoundrags.com": "Unsound Rags", "barnowlballard.com": "Barn Owl Vintage",
                "barnowlseattle.com": "Barn Owl Vintage", "garmentdistrictvintage.com": "Garment District Vintage",
                "shop.intivintage.com": "Intivintage", "timetowastevintage.com": "Time to Waste Vintage",
                "vintagerareusa.com": "Vintage Rare USA", "foulmannered.com": "Foul Mannered",
                "zerosrevival.com": "Zeros Revival", "bandtees.shop": "BandTees.shop", "ypcollective.com": "YP Collective",
                "wycovintage.com": "WyCo Vintage"}
# A UK biker shop selling off shirts from brands that peaked in the 2000s: every shirt it still has counts.
OLD_STOCK_SHOPS = {"rodehawg.co.uk"}
# Vintage resellers: their deadstock and band-tee sections are real vintage, so a decade in the title dates the shirt.
RESELLERS = {"vintagemerch.com", "thecaptainsvintage.com", "highlandthrowbacks.com", "prettyillvintage.com",
             "blackshagvintage.com", "twovaultvintage.com", "unsoundrags.com", "barnowlballard.com", "barnowlseattle.com",
             "garmentdistrictvintage.com", "shop.intivintage.com", "timetowastevintage.com", "vintagerareusa.com",
             "foulmannered.com", "zerosrevival.com", "bandtees.shop", "ypcollective.com", "wycovintage.com"}
DECADE = re.compile(r"\b(?:(?:19)?[6-9]0'?s|2000'?s|y2k|(?:19[6-9]\d|200[0-8]))\b", re.I)
OLD_WORDS = re.compile(r"dead ?stock|new old stock|\bnos\b|old stock|out of print|discontinued|vintage original|"
                       r"original (19|20)\d\d|from the vault|warehouse find|last (one|few)", re.I)


def other_stores():
    """Other Shopify band and pop-culture shops: no dated item numbers, so a shirt needs a year of 2008 or earlier in its
    title or description, a license that peaked by 2008, old-stock wording, or a listing date of 2011 or earlier."""
    out = []
    by_host = {}
    for f in glob.glob(str(DATA / "more" / "*.json")):
        for r in json.load(open(f))["results"]:
            host = re.search(r"//(?:www\.)?([^/]+)", r["url"]).group(1)
            for p in products(r) or []:
                by_host.setdefault(host, {})[p["id"]] = p
    for host, ps in by_host.items():
        # Lethal Threat and Vintage Metal sell current designs only. Resellers sell secondhand vintage, not held stock,
        # so they stay out: the page is for merchandisers and stores that still hold original stock.
        if host in {"lethalthreat.com", "vintagemetal.com.au"} or host in RESELLERS:
            continue
        store = OTHER_STORES.get(host, host)
        for p in ps.values():
            sizes = in_stock(p)
            text = (p.get("product_type") or "") + " " + p["title"]
            if not sizes or not SHIRT.search(text) or NOT_SHIRT.search(text) or re.search(r"brake|\bkids?\b", text, re.I):
                continue
            if host in OLD_STOCK_SHOPS or host in RESELLERS:
                d = DECADE.search(p["title"])
                if host in RESELLERS and re.search(r"\b(2009|201\d|202\d|2010s)\b", p["title"]):
                    continue
                if host in OLD_STOCK_SHOPS:
                    ev = f"old shop stock from {p.get('vendor') or 'the shop'}, a 2000s biker brand" + (
                        f"; title says {d.group(0)}" if d else "")
                    strength = "unsure"
                else:
                    ev = ("vintage reseller" + (f"; title says {d.group(0)}" if d else "; no decade in the title") +
                          ("; listed as deadstock" if OLD_WORDS.search(p["title"] + " " + (p.get("body_html") or "")) else ""))
                    strength = "dated" if d else "unsure"
                kind = kind_of(p["title"], p.get("tags") or [])
                e = era_match(p["title"])
                if kind != "music":
                    kind = e[1] if e else "other"
                price = min(float(v["price"]) for v in p["variants"] if v.get("available"))
                out.append(row(store, f"https://{host}/products/{p['handle']}", p["title"], price, sizes, kind, ev,
                               strength, img(p)))
                continue
            body = re.sub(r"<[^>]+>", " ", p.get("body_html") or "")
            e = era_match(p["title"])
            if re.search(r"mystery|winged peace|mushroom", p["title"], re.I):
                continue
            # a year that is a song or album name ("Prince - 1999") isn't a print date
            y = year_in(re.sub(r"prince\W+1999", "", p["title"], flags=re.I)) or year_in(re.sub(r"prince\W+1999|1999 album", "", body, flags=re.I))
            later = re.search(r"\b(2009|201\d|202\d)\b", p["title"])
            words = OLD_WORDS.search(p["title"] + " " + body)
            listed = int(p.get("created_at", "9999")[:4])
            ev = []
            if y and not later and y >= 1995:  # older years on these shops are the concert pictured, not the print
                ev.append(f"says {y}")
            elif y and y < 1995:
                y = None
            if e:
                ev.append(f"{e[1]} license from {e[0]}")
            if words:
                ev.append(f"listing says \"{words.group(0).lower()}\"" + (" (shop is closing down)" if "cool-shirts" in host else ""))
            if listed <= 2011:
                ev.append(f"listed on this store in {listed}")
            if not ev:
                continue
            strength = "dated" if (listed <= 2011 or (y and not later and words)) else "license" if (e or (y and not later)) else "unsure"
            kind = kind_of(p["title"], p.get("tags") or [])
            if kind != "music" and e:
                kind = e[1]
            if re.search(r"hendrix|garcia|fogerty|grateful|sticky fingers|purple haze|experience|power of soul", p["title"], re.I):
                kind = "music"
            price = min(float(v["price"]) for v in p["variants"] if v.get("available"))
            out.append(row(store, f"https://{host}/products/{p['handle']}", p["title"], price, sizes, kind, "; ".join(ev),
                           strength, img(p)))
    return out


def oldglory():
    """Old Glory's retail site uses the same item numbers as its wholesale store, so it is dated the same way.
    Where the wholesale store carries the same item, its price and link ride along."""
    whole = {}
    for p in load("officialstore_*.json"):
        m = re.match(r"(\d+)", p["variants"][0].get("sku") or "")
        avail = [float(v["price"]) for v in p["variants"] if v.get("available")]
        if m and avail:
            whole[int(m.group(1))] = (min(avail), f"https://officialstore.com/products/{p['handle']}")
    out = []
    for p in load("oldglory/*.json"):
        sizes = in_stock(p)
        text = p["product_type"] + " " + p["title"]
        if not sizes or not SHIRT.search(text) or NOT_SHIRT.search(text):
            continue
        m = re.match(r"(\d+)", p["variants"][0].get("sku") or "")
        n = int(m.group(1)) if m else None
        e = era_match(p["title"])
        tags = set(p.get("tags") or [])
        if re.search(r"\bblank\b", p["title"], re.I):
            continue
        kind = kind_of(p["title"], tags)
        if kind == "music" and p.get("vendor") == "Old Glory" and not BANDS.search(p["title"]):
            kind = "other"  # Old Glory's own hippie and tie-dye designs carry music tags but no band
        if e and kind != "music":
            kind = e[1]
        elif kind != "music":
            kind = ("cartoons" if CARTOON_TAGS & tags else "tv" if (TV_TAGS | {"Movies"}) & tags
                    else "games" if {"Video Games", "Games & Toys"} & tags else "other")
        if n and n < 45000:
            strength, ev = "dated", f"Old Glory item #{n} (under 45,000 = 2008 or earlier)"
        elif n and n < 50000:
            strength, ev = "borderline", f"Old Glory item #{n} (45,000-50,000 = about 2008-09)"
        elif e:
            strength, ev = "unsure", f"item #{n} is later, but the design is for a {e[0]} license"
        else:
            continue
        if e and strength != "unsure":
            ev += f"; license from {e[0]}"
        price = min(float(v["price"]) for v in p["variants"] if v.get("available"))
        r = row("Old Glory", f"https://www.oldglory.com/products/{p['handle']}", p["title"], price, sizes, kind, ev,
                strength, img(p), str(n or ""))
        if n in whole:
            r["wholesale"], r["wholesale_url"] = whole[n]
        out.append(r)
    return out


def build_oldglory():
    out = Path("output/oldglory")
    rows = oldglory()
    order = {"dated": 0, "borderline": 1, "license": 2, "unsure": 3}
    rows.sort(key=lambda r: (order[r["strength"]], int(r["sku"] or 999999)))
    out.mkdir(parents=True, exist_ok=True)
    from .sprites import build as build_sprites
    build_sprites(rows, out / "photos")
    with open(out / "oldglory_2008.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["sku", "title", "price", "wholesale", "sizes", "kind", "strength", "evidence",
                                           "url", "wholesale_url", "image"], extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    tpl = Path(__file__).with_name("old_stock_report.html").read_text()
    a, b = tpl.index('<p class="sub">'), tpl.index("</p></header>")
    tpl = tpl[:a] + ('<p class="sub">Old Glory shirts with item numbers from 2008 or earlier. Old Glory and its wholesale store '
                     '(officialstore.com) share item numbers, so these are dated the same way. <b>Dated by item #</b>: under '
                     '45,000. <b>Borderline</b>: 45,000–50,000, about 2008–09. <b>Unsure</b>: a later item number, but the '
                     'design is for a show, movie or game that peaked by 2008. The red price is Old Glory retail; '
                     '<b>Wholesale</b> is the same item on officialstore.com, when it carries it.') + tpl[b:]
    tpl = tpl.replace("<title>2008-and-Earlier Old Stock</title>", "<title>Old Glory Old Stock</title>")
    tpl = tpl.replace("Old stock · 2008 &amp; earlier</h1>", "Old Glory · 2008 &amp; earlier</h1>")
    a, b = tpl.index("<footer>"), tpl.index("</footer>")
    tpl = tpl[:a] + ("<footer>Read from Old Glory's men's T-shirt section (about 21,000 shirts) on Nov 30, 2026. Old Glory "
                     "lists every one of these as available and prints some designs to order, so an old item number means "
                     "an old design, not a promise the shirt was printed back then. Check tag photos or ask before buying "
                     "in bulk.") + tpl[b:]
    (out / "oldglory_2008.html").write_text(tpl.replace("__DATA__", json.dumps(rows).replace("</", "<\\/")))
    return rows


def kissmuseum():
    """KISS Museum (BigCommerce) sells unworn tour shirts from the 90s and 2000s it still holds; dated by the year in the title."""
    out = []
    for f in glob.glob(str(DATA / "kissmuseum" / "*.json")):
        for r in json.load(open(f))["results"]:
            for li in re.findall(r"<li[^>]*>(.*?)</li>", r["text"], re.S):
                m = re.search(r'class="pname" href="([^"]+)">([^<]+)</a>', li)
                if not m:
                    continue
                url, title = m.group(1), re.sub(r"&amp;", "&", m.group(2)).replace("&quot;", '"')
                if not re.search(r"shirt|tee|raglan|longsleeve", title, re.I):
                    continue
                y = year_in(title)
                if not y or re.search(r"\b(2009|201\d|202\d)\b", title):
                    continue
                pm = re.search(r'p-price">\$?([\d.,]+)', li)
                im = re.search(r'<img alt="[^"]*" src="([^"]+)"|<img alt=\'[^\']*\' src="([^"]+)"', li)
                size = re.search(r"\(Size ([^)]+)\)|Size ([A-Z0-9/]+)$", title)
                worn = re.search(r"\b\d+/10\b|bleach|no tag", title, re.I)
                ev = f"KISS Museum stock; title says {y}" + ("; graded as used" if worn else "; listed new/unworn on most of these")
                out.append(row("KISS Museum", url, title, float(pm.group(1).replace(",", "")) if pm else None,
                               [(size.group(1) or size.group(2)) if size else ""], "music", ev,
                               "dated", (im.group(1) or im.group(2)).replace("&amp;", "&") if im else ""))
    return out


ARCHIVE_STORES = {"rarerecords.com.au": "Rare Records (AU)", "darkivescollectibles.com": "Darkives (Harrison/Journey archive)",
                  "big-mountain-band.myshopify.com": "Big Mountain (band store)"}
BOILER = re.compile(r"we do not sell bootlegs[^.]*\.", re.I)


def archive_stores():
    """Record shops and artist stores that hold original stock from past tours. Shirts count when the listing dates them to
    2008 or earlier (a year, 'previously only available on the YEAR tour', 'new old stock', 'sealed since it was printed')."""
    out, seen = [], set()
    for f in sorted(glob.glob(str(DATA / "archives" / "*.json"))):
        for r in json.load(open(f))["results"]:
            host = re.search(r"//(?:www\.)?([^/]+)", r["url"]).group(1)
            if host in ARCHIVE_STORES:
                for p in products(r) or []:
                    if p["id"] in seen:
                        continue
                    seen.add(p["id"])
                    sizes = in_stock(p)
                    text = (p.get("product_type") or "") + " " + p["title"] + " " + " ".join(p.get("tags") or [])
                    if not sizes or not re.search(r"shirt|tee\b|tank|longsleeve|jersey", text, re.I) or re.search(r"button-up|shoes|cap\b|beanie", text, re.I):
                        continue
                    body = BOILER.sub(" ", re.sub(r"<[^>]+>", " ", p.get("body_html") or ""))
                    alltext = p["title"] + " " + body
                    if re.search(r"replica|reprint|re-issue|reissue", alltext, re.I) or re.search(r"\b(2009|201\d|202\d)\b", p["title"]):
                        continue
                    y = year_in(p["title"]) or year_in(body)
                    nos = re.search(r"new old stock|\bNOS\b|sealed and stored|never been worn|unworn|previously only available|only available on the", alltext, re.I)
                    used = re.search(r"holes?\b|wear on|faded|fade over|stain", body, re.I)
                    if not (y or nos):
                        continue
                    bits = []
                    if y:
                        bits.append(f"says {y}")
                    if nos:
                        bits.append("listing: \"" + nos.group(0).lower() + "\"")
                    if used:
                        bits.append("used, see condition notes")
                    band = p.get("vendor") if p.get("vendor") and not re.search(r"rare records|big mountain merch", p.get("vendor"), re.I) else ""
                    band = re.sub(r"^(.*?)-- (.*)$", r"\2 \1", band).strip()  # Rare Records files people as "Young-- Neil"
                    title = (band.title() + " - " if band and band.lower() not in p["title"].lower() else "") + p["title"]
                    price = min(float(v["price"]) for v in p["variants"] if v.get("available"))
                    if price <= 0:
                        continue
                    out.append(row(ARCHIVE_STORES[host], f"https://{host}/products/{p['handle']}", title, price, sizes, "music",
                                   "; ".join(bits), "dated" if y and not used else "unsure" if used else "license", img(p)))
            elif "ronniejamesdio" in host:
                import html as _h
                for item in re.findall(r"<item>(.*?)</item>", _h.unescape(r["text"]), re.S):
                    t = re.search(r"<title><!\[CDATA\[(.*?)\]\]></title>", item)
                    if not t or not re.search(r"shirt|tee", t.group(1), re.I):
                        continue
                    desc = re.sub(r"<[^>]+>", " ", item)
                    y = year_in(t.group(1)) or year_in(desc)
                    if not y or not re.search(r"vintage|new old stock|not\* reproductions|warehouse|left over", desc + t.group(1), re.I):
                        continue
                    link = re.search(r"https://officialronniejamesdiowebstore\.com/[^\s<\"?]+_p_\d+\.html", item)
                    im = re.search(r'<img src="([^"]+)"', item)
                    pr = re.search(r"Our Price:</b>\s*\$([\d.]+)", item)
                    if not link or link.group(0) in seen:
                        continue
                    seen.add(link.group(0))
                    out.append(row("Official Dio Store", link.group(0), t.group(1), float(pr.group(1)) if pr else None, [""], "music",
                                   f"says {y}; store says these are leftover tour stock found in the Dio warehouse, not reprints",
                                   "dated", im.group(1) if im else ""))
    return out


def build():
    rows = rockabilia() + officialstore() + oldglory() + stylin() + tvstore() + other_stores() + kissmuseum() + archive_stores()
    order = {"dated": 0, "license": 1, "borderline": 2, "unsure": 3}
    rows.sort(key=lambda r: (order[r["strength"]], r["store"], r["title"]))
    OUT.mkdir(parents=True, exist_ok=True)
    from .sprites import build as build_sprites
    build_sprites(rows, OUT / "photos")
    with open(OUT / "old_stock_2008.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    page = (Path(__file__).with_name("old_stock_report.html").read_text()
            .replace("__DATA__", json.dumps(rows).replace("</", "<\\/")))
    (OUT / "old_stock_2008.html").write_text(page)
    return rows


if __name__ == "__main__":
    import sys
    from collections import Counter
    R = build_oldglory() if "oldglory" in sys.argv else build()
    print(len(R), Counter(r["store"] for r in R), Counter(r["kind"] for r in R), Counter(r["strength"] for r in R))

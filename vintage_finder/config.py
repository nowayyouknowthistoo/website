"""What to search for and how often. Edit freely, then restart."""

# Each band: the searches to run on every site. Misspellings and vague titles are where the
# underpriced listings hide, so they're included on purpose.
SEARCHES = {
    "Nirvana": [
        "vintage nirvana", "nirvana single stitch", "nirvana bootleg", "90s nirvana", "nirvana giant tag",
        "nirvana brockum", "nirvana 1992", "nirvana 1993", "nirvana in utero vintage", "nirvana nevermind vintage",
        "kurt cobain vintage", "kurt cobain memorial", "nirvanna", "kurt kobain",
    ],
    "Red Hot Chili Peppers": [
        "vintage red hot chili peppers", "rhcp vintage", "red hot chili peppers single stitch", "red hot chilli peppers vintage",
    ],
    "Sade": ["vintage sade shirt", "sade tour shirt", "sade 1993", "sade love deluxe shirt"],
    "Sub Pop": [
        "vintage sub pop shirt", "sub pop loser shirt", "vintage mudhoney", "vintage l7 shirt", "screaming trees shirt",
        "tad band shirt", "babes in toyland shirt", "hazel sub pop", "dickless shirt", "sister double happiness",
        "afghan whigs vintage", "sebadoh shirt", "supersuckers vintage",
    ],
    "Smashing Pumpkins": ["vintage smashing pumpkins", "smashing pumpkins single stitch", "smashing pumpkins 1996"],
    "Soundgarden": ["vintage soundgarden", "soundgarden single stitch", "soundgarden 1994"],
    "Oasis": ["vintage oasis shirt", "oasis 1997 shirt", "oasis band tee 90s"],
    "Green Day": ["vintage green day", "green day dookie shirt", "green day 1994"],
    "Radiohead": ["vintage radiohead", "radiohead 1997", "radiohead ok computer shirt"],
    "Dinosaur Jr": ["vintage dinosaur jr", "dinosaur jr shirt"],
    "Butthole Surfers": ["vintage butthole surfers", "butthole surfers shirt"],
    "Stone Temple Pilots": ["vintage stone temple pilots", "stone temple pilots 1994"],
    "Nine Inch Nails": ["vintage nine inch nails", "nine inch nails 1994", "nin single stitch"],
    "The Cranberries": ["vintage cranberries shirt", "cranberries 1995 shirt"],
    "Siouxsie": ["vintage siouxsie shirt", "siouxsie and the banshees shirt"],
    "Wu-Tang": ["vintage wu tang shirt", "wu wear vintage"],
    "Metallica": ["vintage metallica shirt", "metallica single stitch", "metallica 1991 shirt"],
    "Pink Floyd": ["vintage pink floyd shirt", "pink floyd 1994 shirt", "pink floyd single stitch"],
    "Rap tees": [
        "vintage tupac shirt", "tupac memorial shirt", "vintage 2pac shirt", "vintage biggie shirt", "vintage dr dre shirt",
        "vintage rap tee", "vintage snoop dogg shirt",
    ],
}

# Broad searches that catch any band, re-run about once a minute on every site so new listings show up fast.
# Shirts from bands not listed above are kept too (shown as "Other band").
FRESH = [
    "band shirt", "band t shirt", "vintage t shirt", "vintage band tee", "single stitch band tee",
    "vintage concert shirt", "vintage tour shirt", "vintage rap tee",
]

SITES = ["depop", "ebay", "poshmark", "mercari", "vinted"]
# Vinted country sites to search ("vinted" above means all of these). Remove any you don't want.
VINTED = ["us", "uk", "de", "cz", "dk", "ie", "pt", "gr", "au"]

# Nothing runs in the background: the app only goes to the sites when you press Search.
# How many result pages each site reads per search, for each depth on the page:
PAGES = {
    "quick":  {"vinted": 2, "ebay": 1, "poshmark": 2, "depop": 2, "mercari": 1},
    "deep":   {"vinted": 6, "ebay": 3, "poshmark": 6, "depop": 6, "mercari": 3},
    "max":    {"vinted": 100, "ebay": 50, "poshmark": 200, "depop": 300, "mercari": 60},  # until the site runs out
}
STOP_AT_KNOWN = True      # on a repeat search, stop paging a site once a page holds nothing new to you
PAGE_GAP_SECONDS = 1.5    # pause between pages of the same site
VINTED_ANY_GAP_SECONDS = 1.0  # all Vinted countries together make at most one request this often
                              # (they share one block list: going faster gets "429 too many requests")
RETRY_AFTER_SECONDS = 6   # a site said "too many requests": wait this long and try that page once more
SEARCH_SECONDS = {"quick": 240, "deep": 900, "max": 3600}  # give up on whatever is still loading after this
NEW_FIRST_TIME_HOURS = 48  # the first time you search something, listings posted this recently count as new
PORT = 8765
DB_PATH = "data/vintage_finder.sqlite"
DEBUG_DIR = "data/debug"  # "Test sites" saves what each site sent here

# When a site blocks the quick way, its pages are loaded in a real Chrome instead (minimized, own profile).
BROWSER = "auto"          # "auto": only for sites that block; "always": every site; "never": don't use Chrome
BROWSER_HEADLESS_FIRST = True  # Chrome runs in the background with no window or tabs on screen
BROWSER_SHOW_WINDOW = False    # True: if a site won't let the hidden Chrome past its check, reopen Chrome with
                               # a window for the rest of that run (it gets in the way, so it's off)
BROWSER_TABS = 6          # pages loading in Chrome at the same time
BROWSER_CHECK_SECONDS = 25  # how long to give a site's "checking your browser" page to pass
BROWSER_PROFILE = "data/chrome-profile"
CHROME_SITES_PATH = "data/chrome_sites.json"  # sites that blocked recently go straight to Chrome ...
CHROME_DAYS = 1                                # ... for this many days, then the quick way is tried again

# The "Ideas" list on the page (and the search box's suggestions): every band and artist searched so far
IDEAS = [
    "Nirvana", "Kurt Cobain", "Nirvana Nevermind", "Nirvana In Utero", "Nirvana Smiley", "Nirvana Bleach",
    "Nirvana Incesticide", "Kurt Cobain memorial", "Red Hot Chili Peppers", "Flea", "Sub Pop", "Smashing Pumpkins",
    "Soundgarden", "Pearl Jam", "Alice in Chains", "Mudhoney", "Melvins", "Screaming Trees", "Green River",
    "Mother Love Bone", "Temple of the Dog", "Mad Season", "TAD", "Dickless", "Babes in Toyland", "Hole",
    "Courtney Love", "L7", "Foo Fighters", "Stone Temple Pilots", "Silverchair", "Bush", "Candlebox", "Toadies",
    "Local H", "Veruca Salt", "The Breeders", "Pixies", "Belly", "Sonic Youth", "Dinosaur Jr", "Sebadoh", "Pavement",
    "Built to Spill", "Modest Mouse", "The Lemonheads", "Teenage Fanclub", "Afghan Whigs", "Urge Overkill",
    "Jesus Lizard", "Butthole Surfers", "Meat Puppets", "Helmet", "Fugazi", "Bikini Kill", "Lollapalooza",
    "Jane's Addiction", "Rage Against the Machine", "Faith No More", "Primus", "Fishbone", "Tool", "Ministry",
    "Nine Inch Nails", "Marilyn Manson", "White Zombie", "Rob Zombie", "Danzig", "Misfits", "Type O Negative",
    "Pantera", "Sepultura", "Slayer", "Megadeth", "Metallica", "Venom", "Korn", "Deftones", "Slipknot", "Sublime",
    "The Offspring", "Green Day", "Weezer", "Beck", "Garbage", "Alanis Morissette", "Sade", "Sinead O'Connor",
    "The Sundays", "The Cranberries", "Cocteau Twins", "Mazzy Star", "Everything But the Girl", "Portishead",
    "Massive Attack", "PJ Harvey", "Bjork", "Sugarcubes", "Tori Amos", "Elastica", "Lush", "Ride", "Slowdive",
    "My Bloody Valentine", "Catherine Wheel", "Swervedriver", "Chapterhouse", "Pale Saints", "Spacemen 3",
    "Spiritualized", "Jesus and Mary Chain", "Red House Painters", "Mercury Rev", "The Flaming Lips", "Grandaddy",
    "Neutral Milk Hotel", "Olivia Tremor Control", "Apples in Stereo", "Oasis", "The Verve", "Radiohead", "Blur",
    "The Cure", "The Smiths", "Morrissey", "Siouxsie and the Banshees", "Bauhaus", "Psychic TV", "Patti Smith",
    "Velvet Underground", "Lou Reed", "Andy Warhol", "Keith Haring", "Frank Kozik", "Ralph Steadman",
    "Fear and Loathing", "Hunter S Thompson", "Sex Pistols", "Dead Kennedys", "Black Flag", "Pink Floyd",
    "Grateful Dead", "Madonna", "Warren Zevon", "Wu-Tang", "GZA", "Wu Wear", "Dr Dre", "Tupac", "Biggie",
    "Snoop Dogg", "Freaknik", "The Strokes", "Crystal Castles", "Animal Collective",
]

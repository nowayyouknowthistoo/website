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
    "max":    {"vinted": 15, "ebay": 5, "poshmark": 12, "depop": 12, "mercari": 6},
}
STOP_AT_KNOWN = True      # on a repeat search, stop paging a site once a page holds nothing new to you
PAGE_GAP_SECONDS = 1.5    # pause between pages of the same site
VINTED_ANY_GAP_SECONDS = 1.0  # all Vinted countries together make at most one request this often
                              # (they share one block list: going faster gets "429 too many requests")
RETRY_AFTER_SECONDS = 6   # a site said "too many requests": wait this long and try that page once more
SEARCH_SECONDS = 240      # give up on whatever is still loading after this
NEW_FIRST_TIME_HOURS = 48  # the first time you search something, listings posted this recently count as new
PORT = 8765
DB_PATH = "data/vintage_finder.sqlite"
DEBUG_DIR = "data/debug"  # "Test sites" saves what each site sent here

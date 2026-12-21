"""Every site: name -> search(query, session, page, state) -> listings. Vinted has one per country."""

from . import depop, ebay, mercari, poshmark, vinted

SOURCES = {
    "depop": lambda q, s, page=1, state=None: depop.search(q, s, page, state),
    "ebay": lambda q, s, page=1, state=None: ebay.search(q, s, page),
    "poshmark": lambda q, s, page=1, state=None: poshmark.search(q, s, page),
    "mercari": lambda q, s, page=1, state=None: mercari.search(q, s, page),
}
for _loop in vinted.COUNTRIES:
    SOURCES[_loop] = (lambda loop: lambda q, s, page=1, state=None: vinted.search(q, s, loop, page))(_loop)

LABELS = {"depop": "Depop", "ebay": "eBay", "poshmark": "Poshmark", "mercari": "Mercari"}
LABELS.update({k: "Vinted " + v[1] for k, v in vinted.COUNTRIES.items()})
LABELS.update({"vinted-de": "Vinted Germany/EU", "vinted-cz": "Vinted Czechia", "vinted-dk": "Vinted Denmark",
               "vinted-us": "Vinted USA", "vinted-uk": "Vinted UK"})
FLAG = {"vinted-us": "US", "vinted-uk": "UK", "vinted-de": "DE", "vinted-cz": "CZ", "vinted-dk": "DK",
        "vinted-ie": "IE", "vinted-pt": "PT", "vinted-gr": "GR", "vinted-au": "AU"}

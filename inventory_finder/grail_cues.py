"""Known-rare variants and tag cues, learned from collector/dealer Instagram accounts (Dec 11, 2026):
@backdoorvintage_, @teeshirtswindler, @rannataraoaoa (Hikki Vintage), @tdatovintage. See IG_NOTES.md.

Each cue only adds a note to a listing ("grail cue: ...") so it stands out; nothing is filtered or re-scored.
"""
import re

CUES = [
    # Nirvana
    (r"poster ?print|jeff ross", "1989 Sub Pop / Bleach 'poster print' (~200 made; blue/purple ~a dozen)"),
    (r"sounds magazine|sounds mag\b", "1991 Sounds Magazine long sleeve (worn by Kurt, Reading '91)"),
    (r"(in utero|nirvana).{0,60}(prototype|sample)|(prototype|sample).{0,60}(in utero|nirvana)",
     "In Utero black prototype/sample (label/friends only, Brockum)"),
    (r"sam the record man|the gazette|\bhmv\b|wfnx|midnight release|record store (release|promo|staff)|"
     r"store (staff|employee)|promo (tee|shirt)", "record-store release / staff promo shirt"),
    (r"backstage pass|\bsogo\b", "Backstage Pass / Sogo (Canada-only prints)"),
    (r"\bacme\b", "Acme tag (Heart Shaped Box on Acme is the rarer version)"),
    (r"muddy banks", "1996 Muddy Banks (The House Inc.)"),
    (r"sea ?horse", "Come As You Are seahorse (originals are 1992)"),
    (r"sliver.{0,30}tie ?dye|tie ?dye.{0,30}sliver", "Sliver tie-dye"),
    (r"pagan cross", "Pagan Cross"),
    (r"(smile|smiley).{0,40}back ?hit|back ?hit.{0,40}(smile|smiley)", "smiley with back hit"),
    # crew / one-off
    (r"(?<!j\. )(?<!j )\bcrew\b(?! ?neck| ?sweatshirt| ?long sleeve| ?t-shirt| ?tee\b| ?shirt| ?sweater)|local crew|crew (shirt|tee|only|sweater|jacket)|all access|\bstaff\b",
     "crew / staff item (often only a dozen made)"),
    (r"palladium", "1994 Hollywood Palladium benefit (AIC / Tool / Primus) bootleg"),
    (r"\balive\b.{0,40}(video|rkcndy|rock ?candy)|rkcndy", "1991 Pearl Jam 'Alive' video shirt (~100 made)"),
    (r"hartford", "1997 RATM / Wu-Tang Hartford-only bootleg"),
    (r"sonic youth.{0,40}sister|sister.{0,40}sonic youth", "Sonic Youth 'Sister' bootleg"),
    (r"soundgarden.{0,40}(nine inch|nin\b)|(nine inch|nin\b).{0,40}soundgarden", "1994 Soundgarden / NIN split"),
    # tags the dealers call out
    (r"\boneita\b", "Oneita tag"), (r"screen ?stars", "Screen Stars tag"), (r"brockum", "Brockum tag"),
    (r"giant\b.{0,10}(tag|tee|shirt|usa)|\bgiant tag", "Giant tag"), (r"tultex", "Tultex tag"),
]
CUE_RE = [(re.compile(p, re.I), n) for p, n in CUES]


def cues(text):
    return [n for p, n in CUE_RE if p.search(text)]

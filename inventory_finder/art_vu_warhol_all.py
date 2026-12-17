"""Velvet Underground / Lou Reed / Nico, Andy Warhol, Keith Haring and other 80s-90s artist merch (Lichtenstein,
Dali, Mapplethorpe, Scharf, Kruger, Holzer, Pettibon, Escher, Magritte, Hockney, Gorey, Kahlo, Peter Max, Nagel,
Kostabi, museum and pop-art tees), all time, every app the fetcher can read (data/crawl30) plus anything matching in
the earlier crawls (data/crawl19-29). Nothing is left out: rows with no 90s sign in the title are labeled
"maybe modern" for the user to judge from the photos.

Usage: python -m inventory_finder.art_vu_warhol_all
Output: output/art_vu_warhol_all/index.html + photos/.
"""
import glob
import json
import re
from collections import Counter
from pathlib import Path

from . import full_hunt as F
from . import rhcp_nirvana_all as R
from .steadman_all import NOT_WEAR

OUT = Path("output/art_vu_warhol_all")
BANDS = [
    ("Velvet Underground / Lou Reed", r"velvet underground|velvet undergound|lou reed|john cale|"
                                      r"\bnico\b.*(velvet|chelsea|warhol|reed)|(velvet|chelsea|warhol|reed).*\bnico\b|"
                                      r"white light.?white heat"),
    ("Andy Warhol", r"warhol"),
    ("Keith Haring", r"haring|pop shop"),
    ("Other artists", r"basquiat|lichtenstein|salvador dal[ií]|\bdal[ií]\b|mapplethorpe|scharf|barbara kruger|"
                      r"jenny holzer|holzer|pettibon|escher|magritte|hockney|gorey|kahlo|peter max|"
                      r"patrick nagel|nagel.*(playboy|duran|\brio\b|80s|art\b)|kostabi|picasso|matisse|van gogh|monet|mir[oó]\b.*(art|museum)|"
                      r"\bklimt\b|dubuffet|rauschenberg|lennon art|tim burton art"),
    ("Museum + pop art", r"museum|moma\b|guggenheim|art institute|louvre|tate modern|pop art|smithsonian|"
                         r"\bgallery\b|exhibition|ausstellung|expo(sition)? .*(art|1\d{3})"),
]

SUB = ("The Velvet Underground (with Lou Reed, Nico and John Cale), Andy Warhol, Keith Haring and other artists with "
       "80s/90s merch: Lichtenstein, Dal\u00ed, Mapplethorpe, Kenny Scharf, Barbara Kruger, Jenny Holzer, Raymond "
       "Pettibon, Escher, Magritte, Hockney, Edward Gorey, Frida Kahlo, Peter Max, Nagel, Kostabi, Picasso, Van Gogh "
       "(Basquiat sits in Other artists too), plus museum, gallery and pop-art tees. __N__ listings, short and long "
       "sleeves, any price, nothing left out. Rows whose title or tag shows a 90s sign say "
       "<b style=\"color:var(--strong)\">90s: strong</b> or <b style=\"color:var(--maybe)\">90s: possible</b>; "
       "everything else says <i>maybe modern</i>, which only means the title gives no 90s clue, so trust your eyes. "
       "Read Dec 17 from Vinted (all 9 country sites for VU / Warhol / Haring, Germany/Portugal/UK/US/Australia for "
       "the rest), Depop, Poshmark, Mercari US, Leboncoin, Kleinanzeigen, Subito, Marktplaats and 2dehands, plus "
       "anything matching in the crawls of the last few days (marked, may have sold). Prices are the seller's price "
       "in USD before fees. Tap a photo to open the listing.")

_clothing = R.clothing
# Vinted's clothing catalogs still carry jewellery, shoes, bags and prints for these names; drop them everywhere.
NOT_TOP = re.compile(r"earring|ohrring|boucles? d.oreille|pendant|pendentif|anh[äa]nger|necklace|collier|kette\b|bracelet|"
                     r"armband|brooch|broche|\bpin'?s?\b|\bbague\b|\bring\b|sneaker|trainer|\bshoes?\b|chaussure|schuh|"
                     r"zapatill|\bboots?\b|scarf|sciarpa|[ée]charpe|schal\b|bufanda|\bsocks?\b|chaussette|socken|"
                     r"\bbag\b|\btote\b|tasche|\bsac\b|borsa|wallet|portemonnaie|purse|serigraph|lithograph|"
                     r"perfume|parfum|\bcap\b|casquette|\bhat\b|\bm[üu]tze|beanie|umbrella|parapluie|\bmask\b|"
                     r"keychain|porte-?cl[ée]|watch\b|swatch|\bmug\b|tasse|\bposter\b|\bcanvas\b|leinwand|"
                     r"phone case|handyh[üu]lle|coque|handbag|clutch|pochette|pouch|messenger|backpack|rucksack|"
                     r"portefeuille|sunglasses|\bbelt\b|g[üu]rtel|large cross|\bdress\b|\bkleid|\brobe\b|vestido|"
                     r"skirt|\brock\b|jupe|gonna|falda|converse|\bpumps\b|heels|dr\.? ?martens|\bb2[37]\b|"
                     r"jeans|trousers|\bpants\b|pantalon|\bhose\b|leggings|shorts|bermuda|bandana|bearbrick|"
                     r"catalogue|catalog\b|softcover|swimsuit|bikini|maillot|badeanzug|\bbra\b|underwear|boxer", re.I)


def clothing(r):
    if NOT_TOP.search(r["title"]):
        return False
    if r["src"] != "Vinted" and NOT_WEAR.search(r["title"]):
        return False
    return _clothing(r)


def rows():
    R.NEW = sorted(glob.glob("data/crawl30/*.txt"))
    R.OLD = sorted(f for n in range(19, 30) for f in glob.glob(f"data/crawl{n}/*.txt"))
    R.clothing = clothing
    R.BANDS, R.BAND_RE = BANDS, [(n, re.compile(p, re.I)) for n, p in BANDS]
    d = R.rows()
    for r in d:
        r["notes"] = [n.replace("(Dec 12-16)", "(Dec 12-17)") for n in r["notes"]]
        if r["level"] not in ("strong", "possible"):
            r["level"] = "modern"
    return d


def main():
    d = rows()
    n = len({r["url"] for r in d})
    F.main(d, OUT, "Velvet Underground + Warhol + art", "Velvet Underground, Warhol, Haring + 80s/90s art shirts: every listing found",
           SUB.replace("__N__", f"{n:,}"), prefix="a")
    page = (OUT / "index.html").read_text()
    m = re.search(r",KINDS=(\[[^\]]*\]),DATA=", page)
    order = ["all", R.LS, R.SP, R.OVER, R.UNDER] + [b for b, _ in BANDS]
    have = set(json.loads(m.group(1)))
    page = page[:m.start(1)] + json.dumps([k for k in order if k in have]) + page[m.end(1):]
    old = 'if(r.level==="modern")return `<div class="era"><i>looks modern</i></div>`;'
    assert old in page
    page = page.replace(old, 'if(r.level==="modern")return `<div class="era"><i>maybe modern</i>'
                             '${r.notes.length?" · "+esc(r.notes.join(", ")):""}</div>`;')
    page = page.replace('["hide","Hide modern"]', '["hide","Hide maybe modern"]')
    (OUT / "index.html").write_text(page)
    return d


if __name__ == "__main__":
    import sys
    d = rows() if "--dry" in sys.argv else main()
    u = {r["url"]: r for r in d}
    print(len(u), Counter(r["src"] for r in u.values()).most_common())
    print(Counter(r["kind"] for r in d).most_common())
    print(Counter(r["level"] for r in u.values()).most_common())

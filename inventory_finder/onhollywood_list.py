"""OnHollywood (Star 500) older stock: 2000s-era designs and clearance pulled from its band pages, with photos.

OnHollywood is a wholesale site (prices need a login) and now shows a bot check, so this list is built from the
pages read on Dec 1, 2026. Output: output/onhollywood/onhollywood.html with photo sheets in output/onhollywood/photos/.
"""
import json
from pathlib import Path

from .sprites import build as build_sprites

OUT = Path("output/onhollywood")
B = "https://www.onhollywood.com/store/"
T = B + "images/T/"
TH = B + "files/images/thumbs/"

# band, design, SKU, warehouse code, stock seen, image, band page id
ROWS = [
    ("Halifax", "Inevitability", "XHADM1B", "Q89", "In stock: Large (up to 3)", TH + "xhadm1b.jpg", 2847, "2006 album"),
    ("Kill Hannah", "Kiss Me", "KI009BM", "B13", "In stock: Small (1 left)", TH + "ki009bm.jpg", 3055, "mid-2000s"),
    ("Kill Hannah", "Shadows", "KI001BM", "S76", "Out of stock", TH + "ki001bm.jpg", 3055, "mid-2000s"),
    ("I Killed the Prom Queen", "Wolves", "IKI58006KR", "T112", "Out of stock", T + "iki58006kr.jpg", 2928, "2000s"),
    ("I Killed the Prom Queen", "Monogram", "IKI57982KR", "U133", "Out of stock", T + "iki57982kr.jpg", 2928, "2000s"),
    ("Saosin", "George", "SO170F", "U124", "Stock not shown", TH + "so170f.jpg", 2567, "2005-06"),
    ("Saosin", "Fierce", "SO144F", "", "Stock not shown", T + "so144f.jpg", 2567, "2005-06"),
    ("Straylight Run", "Flying Hawk", "STR205C", "T127", "Stock not shown", TH + "str205c.gif", 1767, "2004-05"),
    ("Straylight Run", "Crest", "STR204B", "U155", "Stock not shown", TH + "str204b.jpg", 1767, "2004-05"),
    ("Sinai Beach", "Immersed", "SIN226B", "U144", "Stock not shown", TH + "sin226b.jpg", 2541, "2005"),
    ("Somehow Hollow", "Busted (black)", "SOM147B", "T123", "Stock not shown", TH + "som147b.gif", 1528, "2003-04"),
    ("V Shape Mind", "Logo", "VS101MC", "U145", "Stock not shown", TH + "vs101mc.gif", 1689, "2003"),
    ("Zao", "Siamese Twins", "ZA004BM", "T12", "Stock not shown", TH + "za004bm.jpg", 1785, "2000s"),
    ("Thine Eyes Bleed", "Album Cover", "TEB101", "U142", "Stock not shown", TH + "teb101.jpg", 2489, "2005"),
    ("Hellraiser", "Puzzle (clearance)", "HLL0048MGT", "E44", "Clearance", T + "hll0048mgt.jpg", 3766, "movie"),
    ("Hellraiser", "Pin Head (clearance)", "HLL0035MGT", "C48", "Clearance", T + "hll0035mgt.jpg", 3766, "movie"),
    ("Boondock Saints", "A Fire Fight (clearance)", "BDS0029MGT", "C28", "Clearance", T + "bds0029mgt.jpg", 3766, "movie"),
    ("Boondock Saints", "Smoking (clearance)", "BDS0030MGT", "C58", "Clearance", T + "bds0030mgt.jpg", 3766, "movie"),
    ("Cheech & Chong", "Whiskey Label (clearance)", "CCH0026MGT", "C52", "Clearance", T + "cch0026mgt.jpg", 3766, "movie"),
    ("Sebastian Bach", "Photo (clearance)", "SE5810B", "P17", "Clearance", T + "se5810b.jpg", 3766, "music"),
    ("Wanted", "Mods girls tee (clearance)", "WAN1006BR", "U141", "Clearance", T + "wan1006br.jpg", 3766, "2008 movie"),
    ("At the Drive-In", "Turntable flag (clearance)", "ATD14950B-FL", "YFA", "Clearance", T + "atd14950b-fl.jpg", 3766, "flag"),
]


def main():
    rows = [{"band": b, "title": f"{b} ({d})", "sku": s, "loc": l, "stock": st, "image": im,
             "url": f"{B}home.php?cat={c}", "era": e} for b, d, s, l, st, im, c, e in ROWS]
    OUT.mkdir(parents=True, exist_ok=True)
    build_sprites(rows, OUT / "photos")
    page = Path(__file__).with_name("onhollywood_list.html").read_text().replace("__DATA__", json.dumps(rows).replace("</", "<\\/"))
    (OUT / "onhollywood.html").write_text(page)
    return rows


if __name__ == "__main__":
    print(len(main()))

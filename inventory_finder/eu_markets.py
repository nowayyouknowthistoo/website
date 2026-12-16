"""Readers for European second-hand marketplaces fetched with TinyFish (format html, include_selectors ["main"]):
Leboncoin (France), Kleinanzeigen (Germany), Subito (Italy), Marktplaats (Netherlands) and 2dehands (Belgium).

Each reader yields the same row shape as bands_all_page.vinted(): title, brand, size, condition, usd, local, image,
src, where, url. Prices are in euros; usd converts with bands_all_page.RATE.
"""
import html
import re

from . import bands_all_page as A

EUR = A.RATE["€"]
PRICE = re.compile(r"(\d{1,3}(?:[ .\u202f\u00a0]\d{3})*|\d+)(?:,(\d{1,2}))?\s*(?:&nbsp;)?\s*€")


def text(s):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s))).strip()


PRICE_FIRST = re.compile(r"€\s*(\d{1,3}(?:[.\u202f\u00a0]\d{3})*|\d+)(?:,(\d{1,2}|-))?")


def euro(s):
    m = PRICE.search(s) or PRICE_FIRST.search(s)
    if not m:
        return None
    cents = m.group(2) if m.group(2) and m.group(2) != "-" else ""
    return float(re.sub(r"[ .\u202f\u00a0]", "", m.group(1)) + ("." + cents if cents else ""))


def row(title, price, image, url, src, where):
    return {"title": title, "brand": "", "size": "", "condition": "", "usd": round(price / EUR),
            "local": f"{price:g} €", "image": image, "src": src, "where": where, "url": url}


def leboncoin(t):
    for card in t.split('<article aria-label="')[1:]:
        title = html.unescape(card[:card.index('"')])
        href = re.search(r'href="(/ad/[^"]+)"', card)
        img = re.search(r'src="(https://img\.leboncoin\.fr/[^"]+)"', card)
        body = text(card)
        price = euro(body)
        place = re.search(r"Située à ([^.]+)\.", body) or re.search(r"\b(\d{5})\b", body)
        if href and price:
            yield row(title, price, img.group(1).replace("&amp;", "&") if img else "",
                      "https://www.leboncoin.fr" + href.group(1), "Leboncoin (France)",
                      "Leboncoin France" + (f" · {place.group(1)}" if place else "") +
                      (" · ships in France" if "Livraison" in body else " · pickup or ask seller to ship"))


def kleinanzeigen(t):
    for card in re.split(r'<article class="[^"]*" data-adid="', t)[1:]:
        href = re.search(r'data-href="([^"]+)"', card)
        img = re.search(r'src="(https://img\.kleinanzeigen\.de/[^"]+)"', card)
        title = re.search(r'<h2[^>]*>(.*?)</h2>', card, re.S) or re.search(r'<a [^>]*class="ellipsis"[^>]*>(.*?)</a>', card, re.S)
        alt = re.search(r'<img alt="([^"]+?) (?:[A-ZÄÖÜ][^"-]* - [^"]*)?Vorschau"', card)
        body = text(card)
        price = euro(body)
        name = text(title.group(1)) if title else (html.unescape(alt.group(1)) if alt else "")
        if href and price and name:
            yield row(name, price, img.group(1).replace("&amp;", "&") if img else "",
                      "https://www.kleinanzeigen.de" + href.group(1), "Kleinanzeigen (Germany)",
                      "Kleinanzeigen Germany" + (" · Versand möglich (ships in Germany)" if "Versand" in body
                                                 else " · pickup or ask seller to ship"))


def subito(t):
    for card in t.split("<article ")[1:]:
        href = re.search(r'href="(https://www\.subito\.it/[^"]+\.htm)"', card)
        img = re.search(r'src="(https://images\.sbito\.it/[^"]+)"', card)
        title = re.search(r'<h3[^>]*>(.*?)</h3>', card, re.S)
        price = euro(text(card))
        if href and price and title:
            yield row(text(title.group(1)), price, img.group(1).replace("&amp;", "&") if img else "", href.group(1),
                      "Subito (Italy)", "Subito Italy · ships in Italy if the seller offers it")


def hz(t, host, src, where):
    """Marktplaats and 2dehands share one site template (hz-Listing)."""
    for card in t.split('<li class="hz-Listing')[1:]:
        href = re.search(r'href="(/v/[^"]+)"', card)
        img = re.search(r'(?:data-src|src)="(https://[a-z-]+\.(?:marktplaats\.com|2dehands\.com)/[^"]+)"', card)
        title = re.search(r'<img alt="([^"]+)"', card) or re.search(r'title="([^"]+)"', card)
        body = text(card)
        pe = re.search(r'hz-Listing-price__[^"]*">([^<]*)<', card)
        price = euro(html.unescape(pe.group(1))) if pe else None
        if href and price and title:
            name = re.sub(r", (Verzenden|Ophalen|Nieuw|Gebruikt|Zo goed als nieuw|Ophalen of Verzenden)\b.*$", "",
                          html.unescape(title.group(1)))
            yield row(name, price, img.group(1).replace("&amp;", "&") if img else "", f"https://www.{host}{href.group(1)}",
                      src, where + (" · ships" if "Verzenden" in body else " · pickup or ask seller to ship"))


def eu(files):
    seen = set()
    for r in A.results(files):
        u, t = r.get("url", ""), r.get("text") or ""
        if "leboncoin.fr/recherche" in u:
            g = leboncoin(t)
        elif "kleinanzeigen.de/s-" in u:
            g = kleinanzeigen(t)
        elif "subito.it/annunci" in u:
            g = subito(t)
        elif "marktplaats.nl/q/" in u:
            g = hz(t, "marktplaats.nl", "Marktplaats (Netherlands)", "Marktplaats Netherlands")
        elif "2dehands.be/q/" in u:
            g = hz(t, "2dehands.be", "2dehands (Belgium)", "2dehands Belgium")
        else:
            continue
        for x in g:
            if x["url"] not in seen:
                seen.add(x["url"])
                yield x

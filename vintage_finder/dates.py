"""When was a listing posted? Every site leaves a clue, so "new" can mean really newly posted, not just
"first time this app noticed it" (which made old listings pop up as new whenever a search dug deeper).

  Poshmark  the listing id starts with the posting time (exact)
  eBay      the official API gives the listing date (exact); the search page doesn't, the item number goes up
  Mercari   the photo link carries the time the listing was last changed (exact, may be a later edit)
  Vinted    item numbers go up by about 10 million a day: the time is estimated from the number
  Depop     photo numbers go up the same way: estimated from the photo number

Each listing gets:
  posted_at  unix time it was posted (exact or estimated), or None
  posted_est 1 when posted_at is an estimate
  order      a number that only goes up for newer listings on that site (used to decide what's new)
"""

import re
import time
from datetime import datetime, timezone

DAY = 86400.0

# (newest number seen, unix time seen, numbers per day): measured on the sites' newest-first pages,
# Dec 13-21 2026 (about 10 million new Vinted listings a day, 8.5 million Depop photos). The app refines the first two every time it searches (see learn()).
ANCHORS = {
    "vinted": [11289418422, 1797880263.0, 10.0e6],   # 2026-12-21 19:11 UTC
    "depop": [5550005523, 1797880053.0, 8.5e6],      # 2026-12-21 19:07 UTC
}
ESTIMATE_DAYS = 1000  # further back than this the number is too far off the measured pace to guess


def family(site):
    return site.split("-")[0]


def _num(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def depop_photo_number(image):
    m = re.search(r"media-photos\.depop\.com/b\d+/\d+/(\d+)_", image or "")
    return int(m.group(1)) if m else None


def _iso(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).astimezone(timezone.utc).timestamp()
    except (TypeError, ValueError):
        return None


def estimate(fam, number, anchors=None):
    a = (anchors or ANCHORS).get(fam)
    if not a or number is None:
        return None
    top, at, per_day = a
    t = at - (top - number) / per_day * DAY
    if t < at - ESTIMATE_DAYS * DAY:
        return None
    return min(t, time.time())


def learn(fam, numbers, anchors=None, now=None):
    """A newest-first search just showed these numbers: the biggest was posted moments ago at most, so move the
    anchor forward when it's ahead of what the estimate expects."""
    a = (anchors or ANCHORS).get(fam)
    nums = [n for n in numbers if n]
    if not a or not nums:
        return
    now = now or time.time()
    top = max(nums)
    expected = a[0] + (now - a[1]) / DAY * a[2]
    if top > expected:  # the site is ahead of the estimate: posting faster than we thought
        if now - a[1] > DAY / 4 and top > a[0]:  # far enough apart to measure the pace
            a[2] = min(max((top - a[0]) / ((now - a[1]) / DAY), 4e6), 40e6)
        a[0], a[1] = top, now


def stamp(it, anchors=None):
    """Adds posted_at / posted_est / order to a listing (in place) and returns it."""
    site, fam = it.get("site") or "", family(it.get("site") or "")
    posted, est, order = None, 0, None
    if fam == "poshmark":
        m = re.search(r"([0-9a-f]{24})$", str(it.get("id") or ""))
        if m:
            posted = float(int(m.group(1)[:8], 16))
            order = posted
    elif fam == "ebay":
        posted = _iso(it.get("listed_at"))
        order = posted or _num(it.get("id"))
    elif fam == "mercari":
        posted = it.get("updated_at") if isinstance(it.get("updated_at"), (int, float)) else None
        order = posted
    elif fam == "vinted":
        n = _num(it.get("id"))
        order = n
        posted = it.get("photo_at") if isinstance(it.get("photo_at"), (int, float)) else None
        if posted is None:
            posted, est = estimate("vinted", n, anchors), 1
    elif fam == "depop":
        n = _num(it.get("number")) or depop_photo_number(it.get("image"))
        order = n
        posted = _iso(it.get("listed_at"))
        if posted is None:
            posted, est = estimate("depop", n, anchors), 1
    if posted is not None and posted > time.time() + 3600:  # a clock or parsing mistake
        posted = None
    it["posted_at"] = posted
    it["posted_est"] = est if posted is not None else 0
    it["order"] = order
    return it

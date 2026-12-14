# Vintage Finder

Search Depop, eBay, Poshmark and Vinted (9 country sites) at once, keep **every listing it finds**, and tell you
about **newly posted** vintage shirts, running on your own computer as an always-on Mac app.

**Mac app:** `python3 mac_app/build_zip.py` builds `VintageFinder.zip` (installer + app). On the Mac: unzip it on
the home folder (it unzips as "Vintage Finder Download", never the same name as the installed folder), then in
Terminal `bash "Install Vintage Finder.command"` (drag the file in). It installs to `~/VintageFinder`, adds **Vintage
Finder** to Applications (drag it to the Dock), sets it to start quietly at login (`~/Library/LaunchAgents/
local.vintagefinder.plist`) and starts it. The page's **Quit** button stops it. Opening a newer version replaces an
older copy that's still running and copies over what it found. Details: `mac_app/READ ME FIRST.txt`.

- **Everything** (the start view): every listing ever found, from searches and background checks, kept and added
  to as it runs (last `EVERYTHING_DAYS`, up to `EVERYTHING_LIMIT`). Newly posted ones carry a NEW badge.
  **New posts only** switches to just shirts posted since it started watching.
- **Mac notifications** when new shirts are posted (`NOTIFY` in `config.py`).

- **Search box:** searches every site right now and shows everything found, with photos and no filters on. It reads
  several result pages per site (3 per Vinted country, 4 eBay, 5 Poshmark; Depop only lets its first page be read),
  so a search takes up to two minutes and usually brings back thousands. 600 show at a time; "Show more" adds 600.
  Pages per site: `SEARCH_PAGES` in `config.py`.
- **Site tabs:** All · Vinted (with a country picker) · Depop · eBay · Poshmark.

- **Only new posts.** The first time each search runs, it just learns what's already listed (hidden). From then on,
  anything that shows up is a fresh post: it gets a NEW badge, a notification, and a place in "New posts only".
- **Look, then refresh.** The page checks every 3 seconds but doesn't move while you're looking. New finds collect in
  the red **▲ N new shirts posted — show** button at the top (and the tab title). Click it, or press **R**, to see them.
  Listings you've opened are dimmed; "Hide ones I opened" removes them.
- **Search for anything.** Type in the **Watch** box: a band, "t shirt", "band shirt", "metallica", "pink floyd", a
  misspelling. It's searched on every site right away and then about every 45 seconds.
- **Not limited to band names.** Broad searches ("band shirt", "vintage t shirt", "vintage concert shirt", "vintage rap
  tee"…) run about every 90 seconds, and every shirt they find is kept even if the title doesn't name a band
  (shown as **Other band**). Only non-shirts (hats, pants, shoes, posters, vinyl…) are dropped.
- **Your bands** (Nirvana, Sade, Sub Pop bands, Pumpkins, Soundgarden, Oasis, Green Day, Radiohead, NIN, Metallica,
  Pink Floyd, Wu-Tang, Tupac and other rap tees, and more) are each checked about every 2 minutes.
- Filters: hide reprints & modern, looks 90s only, underpriced only, old tag / no tag, site, max price, sound on new.

## Start it without the Mac app

1. Install Python 3.10+ from python.org if you don't have it.
2. Double-click **start-mac.command** (Mac) or **start-windows.bat** (Windows) in the repo folder.
   The first start installs what it needs. Your browser then opens http://localhost:8765.
3. Leave the window open. New listings show up on the page by themselves within seconds.

From a terminal instead: `pip install -r requirements.txt` then `python -m vintage_finder`.

## Make eBay faster and more reliable (optional, free)

Create a free eBay developer account at https://developer.ebay.com, make a production keyset,
and start the finder with:

    EBAY_CLIENT_ID=your-app-id EBAY_CLIENT_SECRET=your-cert-id python -m vintage_finder

It then uses eBay's official search API instead of the public search page.

## Change what it looks for

Easiest: use the Watch box on the page. For permanent changes edit `vintage_finder/config.py`: bands and
searches in `SEARCHES`, broad searches in `FRESH`, and the timers `WATCH_SECONDS`, `FRESH_SECONDS`, `BAND_SECONDS`.
The rules for what counts as vintage, modern or underpriced are in `vintage_finder/vintage.py`.

## If a site shows "blocked" on the page

Sites sometimes rate-limit. The finder keeps going with the other sites and retries next pass.
Each site gets one request every `REQUEST_GAP_SECONDS` (3 s). If a site is blocked often, raise it to 5–8.

## Tests

    python3 -m pytest tests/test_vintage_finder.py tests/test_vintage_finder_basics.py   # readers, failures, chaos run, installer
    python3 tests/page_check.py                                                         # the page in headless Chrome

Tests use saved pages from `data/` and a fake internet that fails on purpose (403/404/429/500, timeouts, bot-check
pages, garbage). Nothing touches the real sites. `VF_SEED=n` changes the chaos run.

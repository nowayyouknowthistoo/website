# Vintage Finder

One search box for Vinted (USA, UK, Germany/EU, Czechia, Denmark, Ireland, Portugal, Greece, Australia), Depop,
eBay, Poshmark and Mercari (USA), on a local web page with photos. Nothing runs in the background: it only goes to
the sites when you press Search.

    python -m vintage_finder                      # the page: http://localhost:8765
    python -m vintage_finder --search "nirvana"   # one search from the command line
    python -m vintage_finder --test               # try every site once and say what each sent back

## How it works

- **Search** runs every site at once (`search_now.py`), each in its own thread, and the page shows results as
  each site's pages arrive. Quick / Deep / Everything sets how many pages each site reads (`config.PAGES`).
- **All-time lists**: every search keeps everything it has ever found (`store.py`). Your past searches are on the
  left; opening one shows its saved results without searching.
- **What's new**: newly *posted* since you last ran that search, worked out from each site's own clue
  (`dates.py`). Poshmark ids contain the posting time; eBay's API and search feed give dates; Mercari's photo link
  has the last-changed time; Vinted item numbers and Depop photo numbers go up by about 10 / 8.5 million a day,
  so their age is estimated (shown with a "~"). A repeat search stops paging a site once a page holds nothing
  newer than last time.
- **Fallbacks** when a site sends a bot check: Vinted tries its results API, Depop reads the search page if its
  results feed fails, eBay tries its search feed (free eBay keys in `ebay_keys.txt` use the official API).
- **Chrome**: a site that still blocks is loaded in a real Chrome (`browser.py`, Playwright driving your
  Chrome in the background with no window, skipping photos/fonts, own profile in `data/chrome-profile`); the site goes straight to Chrome for a day.
  `config.BROWSER` = "auto" / "always" / "never".
- **Test sites** (button on the page) saves what each site sent to `data/debug/<site>.html`.

## Tests (no real internet)

    python3 -m pytest tests/test_vintage_finder.py tests/test_vintage_finder_basics.py
    VF_SEED=3 python3 -m pytest tests/test_vintage_finder.py   # another random pattern of failures
    python3 tests/page_check.py                                # the page in headless Chrome

"""Opens the app's page in a real (headless) Chrome and clicks through everything: site tabs, Vinted countries,
the search box, back to new posts, filters, Quit. Fails on any page error. Screenshots go to SHOTS_DIR.

  python3 tests/page_check.py [SEED] [SHOTS_DIR]
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import test_vintage_finder as T  # noqa: E402
from vintage_finder import config, poller, search_now, server  # noqa: E402
from vintage_finder.store import Store  # noqa: E402

JS = r"""
const { chromium } = require('playwright');
(async () => {
  const [base, shots] = process.argv.slice(2);
  const b = await chromium.launch();
  const errors = [];
  const out = {};
  for (const [name, vp] of [["desktop", {width: 1300, height: 900}], ["phone", {width: 390, height: 844}]]) {
    const p = await b.newPage({viewport: vp});
    p.on('pageerror', e => errors.push(name + ' pageerror: ' + e.message));
    p.on('console', m => { if (m.type() === 'error' && !/Failed to load resource|ERR_|net::/.test(m.text())) errors.push(name + ' console: ' + m.text()); });
    p.on('dialog', d => d.accept());
    await p.goto(base + '/');
    await p.waitForSelector('.tab');
    await p.waitForTimeout(800);
    const r = {};
    r.cards_all = await p.locator('.card').count();
    r.view_all_on = await p.getAttribute('#viewAll', 'aria-pressed');
    await p.click('#viewNew'); await p.waitForTimeout(800);
    r.cards_new = await p.locator('.card').count();
    await p.click('#viewAll'); await p.waitForTimeout(800);
    r.cards_all_again = await p.locator('.card').count();
    r.badges_new = await p.locator('.card .new').count();  // in Everything, NEW marks the newly posted ones
    for (const s of ['vinted', 'depop', 'ebay', 'poshmark']) {
      await p.click(`.tab[data-s="${s}"]`);
      await p.waitForTimeout(150);
      const sites = await p.$$eval('.card .site', els => [...new Set(els.map(e => e.textContent.split(' ')[0]))]);
      r['tab_' + s] = {cards: await p.locator('.card').count(), sites};
    }
    await p.click('.tab[data-s="vinted"]');
    const opts = await p.$$eval('#country option', o => o.map(x => x.value).filter(Boolean));
    r.countries = {};
    for (const c of opts) {
      await p.selectOption('#country', c);
      await p.waitForTimeout(80);
      r.countries[c] = await p.locator('.card').count();
    }
    await p.selectOption('#country', '');
    await p.click('.tab[data-s=""]');
    if (name === 'desktop') await p.screenshot({path: shots + '/inbox.png'});
    // the search box
    await p.fill('#searchIn', 'nirvana');
    await p.press('#searchIn', 'Enter');
    await p.waitForSelector('#mode:not([hidden])', {timeout: 60000});
    await p.waitForTimeout(400);
    r.search_cards = await p.locator('.card').count();
    r.search_status = await p.textContent('#status');
    r.search_hide_modern = await p.getAttribute('#hideModern', 'aria-pressed');
    r.show_more = await p.locator('#showMore').count();
    if (r.show_more) { await p.click('#showMore'); await p.waitForTimeout(300); r.after_more = await p.locator('.card').count(); }
    for (const s of ['vinted', 'depop', 'ebay', 'poshmark']) {
      await p.click(`.tab[data-s="${s}"]`);
      await p.waitForTimeout(100);
      r['search_tab_' + s] = await p.locator('.card').count();
    }
    await p.click('.tab[data-s=""]');
    if (name === 'desktop') await p.screenshot({path: shots + '/search.png'});
    if (name === 'phone') await p.screenshot({path: shots + '/phone.png'});
    // filters
    for (const id of ['vintageOnly', 'dealsOnly', 'hideModern', 'hideOpened']) { await p.click('#' + id); await p.waitForTimeout(150); }
    await p.fill('#q', 'single stitch'); await p.waitForTimeout(100);
    await p.fill('#maxp', '50'); await p.waitForTimeout(100);
    await p.selectOption('#sort', 'low');
    await p.selectOption('#tag', 'old tag');
    r.overflow = await p.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    await p.click('#back');
    await p.waitForTimeout(500);
    r.back_mode_hidden = await p.$eval('#mode', e => e.hidden);
    out[name] = r;
    await p.close();
  }
  // Quit last
  const p = await b.newPage();
  p.on('dialog', d => d.accept());
  await p.goto(base + '/');
  await p.waitForSelector('#quit');
  await p.click('#quit');
  await p.waitForTimeout(1000);
  out.quit_text = await p.textContent('body');
  await b.close();
  console.log(JSON.stringify({errors, out}));
})();
"""


def main(seed=1, shots=None):
    shots = shots or tempfile.mkdtemp()
    Path(shots).mkdir(parents=True, exist_ok=True)
    d = tempfile.mkdtemp()
    config.WATCHES_PATH = str(Path(d) / "w.json")
    netw = T.FakeNet(seed, fail_rate=0.25)
    search_now.session = lambda: T.FakeSession(netw)
    config.SEARCH_PAGE_GAP_SECONDS = 0.05
    config.VINTED_ANY_GAP_SECONDS = 0
    st = Store(str(Path(d) / "vf.sqlite"))
    # fill the inbox with real listings from every site, as "newly posted"
    s = T.FakeSession(T.FakeNet(seed, fail_rate=0))
    for loop in poller.loops():
        st.save([], query="seed", site=loop)
        items = []
        for _ in range(8):  # saved pages vary in size: use a full one
            try:
                got = poller.SOURCES[loop]("nirvana", s)
            except Exception:
                got = []
            items = got if len(got) > len(items) else items
        st.db.execute("insert or ignore into searched values (?,?)", (loop, "x"))
        st.save(items[:40], query="nirvana", site=None)
    # and listings that were already up when it first looked (the Everything view shows these too)
    for loop in ("depop", "vinted-uk"):
        try:
            st.save(poller.SOURCES[loop]("band shirt", s)[:30], query="already up", site=loop, old=True)
        except Exception:
            pass
    port = T.free_port()
    srv = server.make_server(st, port)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    js = Path(d) / "check.js"
    js.write_text(JS)
    r = subprocess.run(["node", str(js), f"http://127.0.0.1:{port}", shots], capture_output=True, text=True, timeout=300,
                       cwd="/tmp")
    if r.returncode:
        raise SystemExit("browser check crashed:\n" + r.stderr[-3000:])
    res = json.loads(r.stdout.strip().splitlines()[-1])
    o = res["out"]
    problems = list(res["errors"])
    for name in ("desktop", "phone"):
        x = o[name]
        if x["view_all_on"] != "true":
            problems.append(f"{name}: doesn't start on Everything")
        if not (x["cards_all"] > x["cards_new"] > 0 and x["cards_all_again"] == x["cards_all"]):
            problems.append(f"{name}: Everything {x['cards_all']} / New only {x['cards_new']} / again {x['cards_all_again']}")
        if x["cards_all"] < 600 and x["badges_new"] != x["cards_new"]:  # (later checks add search results on top)
            problems.append(f"{name}: {x['badges_new']} NEW badges in Everything for {x['cards_new']} new posts")
        if x["cards_all"] < 50:
            problems.append(f"{name}: inbox shows only {x['cards_all']} cards")
        for site in ("vinted", "depop", "ebay", "poshmark"):
            t = x["tab_" + site]
            if not t["cards"] or t["sites"] != [site]:
                problems.append(f"{name}: {site} tab shows {t}")
            if not x["search_tab_" + site] and f"{site}: 0" not in x["search_status"] and site not in x["search_status"]:
                problems.append(f"{name}: search {site} tab empty with no reason given")
        if len(x["countries"]) != 9 or sum(1 for v in x["countries"].values() if v) < 7:
            problems.append(f"{name}: Vinted country picker {x['countries']}")
        if x["search_hide_modern"] != "false":
            problems.append(f"{name}: search results start with 'hide modern' on")
        if x["search_cards"] > 600 or (x["search_cards"] == 600) != bool(x["show_more"]):
            problems.append(f"{name}: {x['search_cards']} cards but Show more button={x['show_more']}")
        if x["show_more"] and x.get("after_more", 0) <= 600:
            problems.append(f"{name}: Show more didn't show more ({x.get('after_more')})")
        if x["search_cards"] < 50:
            problems.append(f"{name}: search showed {x['search_cards']} cards")
        if x["overflow"] > 0:
            problems.append(f"{name}: page wider than the screen by {x['overflow']}px")
        if not x["back_mode_hidden"]:
            problems.append(f"{name}: Back to new posts didn't go back")
    if "stopped" not in o["quit_text"]:
        problems.append("Quit didn't stop it: " + o["quit_text"][:100])
    print(json.dumps({k: (v if k == "quit_text" else {kk: vv for kk, vv in v.items() if kk != "search_status"})
                      for k, v in o.items()}, indent=None)[:1500])
    print("search status line:", o["desktop"]["search_status"][:300])
    if problems:
        raise SystemExit("PAGE PROBLEMS:\n  " + "\n  ".join(problems))
    print(f"page check OK (seed {seed}), screenshots in {shots}")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 1, sys.argv[2] if len(sys.argv) > 2 else None)

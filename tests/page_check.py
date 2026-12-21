"""Opens the app's page in a real (headless) Chrome against a fake, flaky internet and clicks through everything:
search, streaming results, site and Vinted-country chips, sorting, filters, past searches, Everything saved,
Test sites, Quit. Fails on any page error. Screenshots go to SHOTS_DIR.

  python3 tests/page_check.py [SEED] [SHOTS_DIR]
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import test_vintage_finder as T  # noqa: E402
from vintage_finder import config, search_now, server  # noqa: E402
from vintage_finder.store import Store  # noqa: E402

JS = r"""
const { chromium } = require('playwright');
(async () => {
  const [base, shots] = process.argv.slice(2);
  const b = await chromium.launch();
  const errors = [];
  const out = {};
  const prices = async p => (await p.$$eval('.card .price', els => els.map(e => parseFloat((e.firstChild ? e.firstChild.textContent : '').replace(/[^0-9.]/g, '')) || 0)));
  for (const [name, vp] of [["desktop", {width: 1300, height: 900}], ["phone", {width: 390, height: 844}]]) {
    const p = await b.newPage({viewport: vp, deviceScaleFactor: name === 'desktop' ? 1 : 2});
    p.on('pageerror', e => errors.push(name + ' pageerror: ' + e.message));
    p.on('console', m => { if (m.type() === 'error' && !/Failed to load resource|ERR_|net::/.test(m.text())) errors.push(name + ' console: ' + m.text()); });
    p.on('dialog', d => d.accept());
    await p.goto(base + '/');
    await p.waitForSelector('.chip');
    const r = {};
    r.empty_text = await p.textContent('#grid');
    r.chips = await p.locator('.chip').count();
    const q = name === 'desktop' ? 'nirvana' : 'sade';
    await p.fill('#q', q);
    await p.press('#q', 'Enter');
    await p.waitForSelector('.pill', {timeout: 20000});
    r.pills = await p.locator('.pill').count();
    await p.waitForFunction(() => !document.querySelector('.pill.busy'), null, {timeout: 120000});
    await p.waitForTimeout(500);
    r.cards = await p.locator('.card').count();
    r.count = await p.textContent('#count');
    r.note = await p.textContent('#note');
    r.err_pills = await p.locator('.pill.err').count();
    r.ok_pills = await p.locator('.pill.ok').count();
    if (name === 'desktop') await p.screenshot({path: shots + '/search.png'});
    if (name === 'phone') await p.screenshot({path: shots + '/phone.png'});
    await p.selectOption('#sort', 'low'); await p.waitForTimeout(300);
    const low = await prices(p); r.sorted_low = low.slice(0, 40).every((x, i, a) => !i || a[i - 1] <= x);
    await p.selectOption('#sort', 'high'); await p.waitForTimeout(300);
    const high = await prices(p); r.sorted_high = high.slice(0, 40).every((x, i, a) => !i || a[i - 1] >= x);
    await p.selectOption('#sort', 'new');
    for (const s of ['vinted', 'depop', 'poshmark', 'mercari', 'ebay']) {
      await p.click(`.chip[data-s="all"]`); await p.click(`.chip[data-s="${s}"]`); await p.waitForTimeout(200);
      r['only_' + s] = {cards: await p.locator('.card').count(),
                        sites: await p.$$eval('.card .site', els => [...new Set(els.map(e => e.textContent.split(' ')[0]))])};
    }
    await p.click(`.chip[data-s="all"]`); await p.click(`.chip[data-s="vinted-uk"]`); await p.waitForTimeout(200);
    r.only_uk = await p.$$eval('.card .site', els => [...new Set(els.map(e => e.textContent))]);
    await p.click(`.chip[data-s="all"]`);
    await p.fill('#max', '30'); await p.waitForTimeout(200);
    r.under30 = (await prices(p)).every(x => x <= 30);
    await p.fill('#max', '');
    await p.fill('#filter', 'zzzznotfound'); await p.waitForTimeout(200);
    r.filtered_none = await p.locator('.card').count();
    await p.fill('#filter', '');
    await p.click('#clothes'); await p.waitForTimeout(200); r.clothes = await p.locator('.card').count(); await p.click('#clothes');
    if (await p.locator('#more').isVisible()) { const n = await p.locator('.card').count(); await p.click('#more'); await p.waitForTimeout(300); r.more = (await p.locator('.card').count()) > n; }
    r.overflow = await p.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    if (name === 'desktop') {
      // the same search again: nothing newly posted on the same saved pages
      await p.click('#go');
      await p.waitForTimeout(800);
      await p.waitForFunction(() => !document.querySelector('.pill.busy') && !document.querySelector('#go').disabled, null, {timeout: 120000});
      r.again_note = await p.textContent('#note');
      r.again_new_badges = await p.locator('.card .badge').count();
      r.past = await p.locator('.past[data-q]').count();
      await p.click('#everything'); await p.waitForTimeout(800);
      r.everything = await p.locator('.card').count();
      await p.click('.past[data-q]'); await p.waitForTimeout(800);
      r.past_open = await p.textContent('#note');
      await p.click('#testbtn');
      await p.waitForFunction(() => /Site test/.test(document.querySelector('#testout').textContent) && !document.querySelector('.pill.busy'), null, {timeout: 120000});
      await p.waitForTimeout(900);
      r.test_out = await p.textContent('#testout');
      await p.screenshot({path: shots + '/test.png'});
    }
    out[name] = r;
    await p.close();
  }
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
    config.DEBUG_DIR = str(Path(d) / "debug")
    netw = T.FakeNet(seed, fail_rate=0.0)  # failures have their own tests; here a repeat search must match
    search_now.session = lambda: T.FakeSession(netw)
    search_now._sessions.clear()
    st = Store(str(Path(d) / "vf.sqlite"))
    srv = server.make_server(st, T.free_port())
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    js = Path(d) / "check.js"
    js.write_text(JS)
    try:
        r = subprocess.run(["node", str(js), base, shots], capture_output=True, text=True, timeout=600,
                           env=dict(os.environ, NODE_PATH=subprocess.run(["npm", "root", "-g"], capture_output=True,
                                                                         text=True).stdout.strip()))
    except FileNotFoundError:
        print("SKIP: node isn't installed")
        return 0
    if "Cannot find module 'playwright'" in r.stderr:
        print("SKIP: playwright isn't installed")
        return 0
    try:
        res = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        print(r.stdout, r.stderr)
        return 1
    o, problems = res["out"], list(res["errors"])
    for name in ("desktop", "phone"):
        x = o.get(name) or {}
        want = {
            "results arrive": x.get("cards", 0) >= 50,
            "a pill per site": x.get("pills") == len(search_now.sites_for()),
            "every site finishes": x.get("ok_pills", 0) + x.get("err_pills", 0) == x.get("pills"),
            "price low to high": x.get("sorted_low"),
            "price high to low": x.get("sorted_high"),
            "each site chip shows only that site": all(
                x.get("only_" + s, {}).get("sites") in ([], [lab]) for s, lab in
                (("vinted", "Vinted"), ("depop", "Depop"), ("poshmark", "Poshmark"), ("mercari", "Mercari"), ("ebay", "eBay"))),
            "Vinted UK chip": x.get("only_uk") in ([], ["Vinted UK"]),
            "max price filter": x.get("under30"),
            "word filter": x.get("filtered_none") == 0,
            "no sideways scrolling": (x.get("overflow") or 0) <= 1,
        }
        if name == "desktop":
            want.update({
                "repeat search: nothing new": x.get("again_new_badges") == 0 and "Nothing newly posted" in (x.get("again_note") or ""),
                "past search listed": x.get("past", 0) >= 1,
                "Everything saved": x.get("everything", 0) >= x.get("cards", 0) - 1,
                "past search opens without searching": "nothing searched" in (x.get("past_open") or ""),
                "Test sites": "Site test" in (x.get("test_out") or "") and "Vinted UK" in (x.get("test_out") or ""),
            })
        problems += [f"{name}: {k}" for k, ok in want.items() if not ok]
    if "stopped" not in (o.get("quit_text") or ""):
        problems.append("Quit didn't stop it")
    print(json.dumps(o, indent=1)[:6000])
    print("screenshots:", shots)
    if problems:
        print("PROBLEMS:\n  " + "\n  ".join(problems))
        return 1
    print("page check OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]) if len(sys.argv) > 1 else 1, sys.argv[2] if len(sys.argv) > 2 else None))

"""Loads pages through a real Chrome when a site blocks the quick way (Cloudflare / DataDome "prove you're
human" pages). A real Chrome passes those checks the way your own browsing does. It runs minimized, keeps its
own profile in data/chrome-profile (so passed checks are remembered), and is only started when a site needs it.

BrowserSession has the same .get() as the quick connection, so every site reader works with either.
"""

import asyncio
import json
import os
import re
import threading
from pathlib import Path
from urllib.parse import urlencode

from . import config

CHALLENGE = re.compile(r"<title>\s*(Just a moment|Attention Required|Access denied|Pardon Our Interruption)|"
                       r"cf-chl|challenge-platform|captcha-delivery|px-captcha", re.I)


def available():
    try:
        import playwright  # noqa: F401
        return True
    except ImportError:
        return False


class Resp:
    def __init__(self, status, text, url):
        self.status_code, self.text, self.url, self.reason = status, text, url, ""

    def json(self):
        return json.loads(self.text)


class _Chrome:
    """One Chrome for the whole app, driven from its own thread."""

    def __init__(self):
        self.loop, self.ctx, self.err, self.pw = None, None, None, None
        self.lock = threading.Lock()
        self.origins = {}

    def _ensure_loop(self):
        if self.loop:
            return
        ready = threading.Event()

        def run():
            self.loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self.loop)
            ready.set()
            self.loop.run_forever()
        threading.Thread(target=run, daemon=True, name="chrome").start()
        ready.wait()

    async def _launch(self):
        from playwright.async_api import async_playwright
        self.pw = await async_playwright().start()
        headless = bool(os.environ.get("VF_HEADLESS")) or config.BROWSER_HEADLESS
        args = ["--disable-background-timer-throttling", "--disable-renderer-backgrounding",
                "--disable-backgrounding-occluded-windows", "--no-first-run", "--no-default-browser-check"]
        if not headless:
            args += ["--window-position=40,40", "--window-size=1200,850"]
        Path(config.BROWSER_PROFILE).mkdir(parents=True, exist_ok=True)
        tries = []
        if os.environ.get("VF_CHROME"):
            tries.append({"executable_path": os.environ["VF_CHROME"]})
        tries += [{"channel": "chrome"}, {"channel": "msedge"}, {}]  # your Chrome, Edge, or Playwright's own
        problems = []
        for extra in tries:
            try:
                self.ctx = await self.pw.chromium.launch_persistent_context(
                    config.BROWSER_PROFILE, headless=headless, args=args, viewport={"width": 1200, "height": 850},
                    locale="en-US", **extra)
                break
            except Exception as e:
                problems.append(f"{extra or 'built-in'}: {str(e).splitlines()[0][:150]}")
        if not self.ctx:
            raise RuntimeError("couldn't open Chrome (" + "; ".join(problems) + ")")
        self.sem = asyncio.Semaphore(config.BROWSER_TABS)
        if not headless and config.BROWSER_MINIMIZED:
            try:  # keep it out of the way
                page = self.ctx.pages[0] if self.ctx.pages else await self.ctx.new_page()
                cdp = await self.ctx.new_cdp_session(page)
                win = await cdp.send("Browser.getWindowForTarget")
                await cdp.send("Browser.setWindowBounds", {"windowId": win["windowId"], "bounds": {"windowState": "minimized"}})
            except Exception:
                pass

    def start(self):
        with self.lock:
            if self.ctx:
                return
            if self.err:
                raise RuntimeError(self.err)
            self._ensure_loop()
            try:
                asyncio.run_coroutine_threadsafe(self._launch(), self.loop).result(timeout=90)
            except Exception as e:
                self.err = str(e) if "Chrome" in str(e) else f"couldn't open Chrome: {type(e).__name__}: {e}"
                raise RuntimeError(self.err)

    async def _wait_past_check(self, page, seconds):
        html = await page.content()
        waited = 0.0
        while CHALLENGE.search(html[:300000]) and waited < seconds:
            await asyncio.sleep(1)
            waited += 1
            try:
                html = await page.content()
            except Exception:  # the check reloads the page
                await asyncio.sleep(1)
        return html, not CHALLENGE.search(html[:300000])

    async def _origin_page(self, origin):
        page = self.origins.get(origin)
        if page and not page.is_closed():
            return page
        page = await self.ctx.new_page()
        await page.goto(origin + "/", wait_until="domcontentloaded", timeout=45000)
        await self._wait_past_check(page, config.BROWSER_CHECK_SECONDS)
        self.origins[origin] = page
        return page

    async def _get(self, url, origin=None):
        async with self.sem:
            if origin:  # a site's own data feed: ask for it from inside the site's page, like the site does
                page = await self._origin_page(origin)
                got = await page.evaluate(
                    """async (u) => { try { const r = await fetch(u, {credentials: 'include', headers: {accept: 'application/json'}});
                       return [r.status, await r.text()]; } catch (e) { return [0, String(e)]; } }""", url)
                return Resp(got[0] or 599, got[1], url)
            page = await self.ctx.new_page()
            try:
                r = await page.goto(url, wait_until="domcontentloaded", timeout=45000)
                status = r.status if r else 200
                html, passed = await self._wait_past_check(page, config.BROWSER_CHECK_SECONDS)
                if passed:
                    try:  # pages that fill in their listings with scripts (Mercari)
                        await page.wait_for_load_state("networkidle", timeout=8000)
                    except Exception:
                        pass
                    html = await page.content()
                    if status in (403, 429, 503):  # that was the check itself, now passed
                        status = 200
                else:
                    status = 403
                return Resp(status, html, page.url)
            finally:
                await page.close()

    def get(self, url, origin=None, timeout=120):
        self.start()
        return asyncio.run_coroutine_threadsafe(self._get(url, origin), self.loop).result(timeout=timeout)

    def close(self):
        if self.ctx and self.loop:
            try:
                asyncio.run_coroutine_threadsafe(self.ctx.close(), self.loop).result(timeout=10)
            except Exception:
                pass


CHROME = _Chrome()

# A site's data feeds are fetched from inside the site's own page
FEEDS = [(re.compile(r"^https://webapi\.depop\.com/"), "https://www.depop.com"),
         (re.compile(r"^https://(www\.vinted\.[a-z.]+)/api/"), None)]


class BrowserSession:
    """Drop-in for the quick connection: .get(url, params=..., headers=..., timeout=...)."""

    _vinted_ready = True  # Chrome keeps Vinted's cookie itself
    via = "Chrome"

    def get(self, url, params=None, headers=None, timeout=None, **kw):
        if params:
            url += ("&" if "?" in url else "?") + urlencode(params)
        origin = None
        for pat, home in FEEDS:
            m = pat.match(url)
            if m:
                origin = home or f"https://{m.group(1)}"
        return CHROME.get(url, origin)

    def post(self, url, **kw):
        raise RuntimeError("not available in Chrome mode")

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
import time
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
        self.loop, self.ctx, self.err, self.err_at, self.pw = None, None, None, 0.0, None
        self.lock = threading.Lock()
        self.origins, self.visible, self.restarting = {}, False, None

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

    async def _step(self, name, coro, secs):
        try:
            return await asyncio.wait_for(coro, secs)
        except asyncio.TimeoutError:
            raise RuntimeError(f"{name} took longer than {secs}s")

    async def _launch(self, visible=False):
        from playwright.async_api import async_playwright
        if os.environ.get("VF_HEADLESS"):
            visible = False
        if not self.pw:
            self.pw = await self._step("starting the Chrome helper", async_playwright().start(), 60)
        headless = not visible
        args = ["--disable-background-timer-throttling", "--disable-renderer-backgrounding",
                "--disable-backgrounding-occluded-windows", "--no-first-run", "--no-default-browser-check"]
        if visible:
            args += ["--window-position=60,60", "--window-size=1100,800"]
        Path(config.BROWSER_PROFILE).mkdir(parents=True, exist_ok=True)
        tries = []
        if os.environ.get("VF_CHROME"):
            tries.append({"executable_path": os.environ["VF_CHROME"]})
        tries += [{"channel": "chrome"}, {"channel": "msedge"}, {}]  # your Chrome, Edge, or Playwright's own
        problems = []
        for extra in tries:
            name = extra.get("channel") or ("chrome at " + extra["executable_path"] if extra else "built-in chromium")
            try:
                self.ctx = await self._step(f"opening {name}", self.pw.chromium.launch_persistent_context(
                    config.BROWSER_PROFILE, headless=headless, args=args, viewport={"width": 1200, "height": 850},
                    locale="en-US", timeout=45000, **extra), 60)
                self.visible = visible
                break
            except Exception as e:
                problems.append(f"{name}: {str(e).splitlines()[0][:160] if str(e) else type(e).__name__}")
        if not self.ctx:
            raise RuntimeError("couldn't open Chrome (" + "; ".join(problems) + ")")
        self.sem = asyncio.Semaphore(config.BROWSER_TABS)
        self.origins = {}

        async def skip_heavy(route):  # only the listings are needed: no photos, videos or fonts (much faster)
            try:
                if route.request.resource_type in ("image", "media", "font"):
                    await route.abort()
                else:
                    await route.continue_()
            except Exception:
                pass
        try:
            await self.ctx.route("**/*", skip_heavy)
        except Exception:
            pass

    async def _restart_visible(self):
        """A site wouldn't let the hidden Chrome past its check: reopen Chrome with a window (once)."""
        if self.visible:
            return False
        try:
            await self._step("closing Chrome", self.ctx.close(), 20)
        except Exception:
            pass
        self.ctx = None
        await self._launch(visible=True)
        return True

    def start(self):
        with self.lock:
            if self.ctx:
                return
            if self.err and time.time() - self.err_at < 60:  # don't hammer a Chrome that just failed to open
                raise RuntimeError(self.err)
            self._ensure_loop()
            try:
                asyncio.run_coroutine_threadsafe(self._launch(visible=not config.BROWSER_HEADLESS_FIRST), self.loop).result(timeout=200)
                self.err = None
            except Exception as e:
                msg = str(e) or type(e).__name__
                self.err = msg if "Chrome" in msg or "took longer" in msg else f"couldn't open Chrome: {type(e).__name__}: {msg}"
                self.err_at = time.time()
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
        can_show = not os.environ.get("VF_HEADLESS")
        for attempt in (1, 2):
            try:
                r = await self._get_once(url, origin)
            except Exception:
                if attempt == 1 and self.restarting:  # Chrome was being reopened under this page
                    await self.restarting
                    continue
                raise
            if (attempt == 1 and r.status_code == 403 and r.blocked_check and can_show and not self.visible
                    and config.BROWSER_SHOW_WINDOW):
                if not self.restarting:
                    self.restarting = asyncio.ensure_future(self._restart_visible())
                await self.restarting
                continue
            return r

    async def _get_once(self, url, origin=None):
        async with self.sem:
            if origin:  # a site's own data feed: ask for it from inside the site's page, like the site does
                page = await self._origin_page(origin)
                got = await page.evaluate(
                    """async (u) => { try { const r = await fetch(u, {credentials: 'include', headers: {accept: 'application/json'}});
                       return [r.status, await r.text()]; } catch (e) { return [0, String(e)]; } }""", url)
                r = Resp(got[0] or 599, got[1], url)
                r.blocked_check = False
                return r
            page = await self.ctx.new_page()
            try:
                resp = await page.goto(url, wait_until="domcontentloaded", timeout=45000)
                status = resp.status if resp else 200
                html, passed = await self._wait_past_check(page, config.BROWSER_CHECK_SECONDS)
                if passed:
                    if "mercari." in url:  # Mercari fills in its listings with scripts after the page loads
                        try:
                            await page.wait_for_selector("[data-itemprice]", timeout=10000)
                        except Exception:
                            pass
                    html = await page.content()
                    if status in (403, 429, 503):  # that was the check itself, now passed
                        status = 200
                else:
                    status = 403
                r = Resp(status, html, page.url)
                r.blocked_check = not passed
                return r
            finally:
                await page.close()

    def get(self, url, origin=None, timeout=120):
        self.start()
        try:
            return asyncio.run_coroutine_threadsafe(self._get(url, origin), self.loop).result(timeout=timeout)
        except TimeoutError:
            raise RuntimeError(f"Chrome took longer than {timeout}s to load the page")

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

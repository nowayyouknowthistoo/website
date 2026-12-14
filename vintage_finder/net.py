"""HTTP session and site errors. Uses curl_cffi (connects the way Chrome does) when installed."""

import os
import re

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")

try:
    from curl_cffi import requests as _req

    CHROME = True

    def session():
        return _req.Session(impersonate="chrome")
except ImportError:  # plain requests: eBay works, Vinted and Depop will probably block it
    import requests as _req

    CHROME = False

    def session():
        s = _req.Session()
        s.headers["User-Agent"] = UA
        return s

HEADERS = {"Accept-Language": "en-US,en;q=0.9"} if CHROME else {"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"}

CHALLENGE = re.compile(r"cf-chl|challenge-platform/h/|captcha|datadome|px-captcha|Access Denied|Just a moment",
                       re.I)


class SiteError(Exception):
    """A site said no. blocked=True means slow down for a while (403/429/challenge page)."""

    def __init__(self, msg, blocked=False):
        super().__init__(msg)
        self.blocked = blocked

    @staticmethod
    def check(r, name):
        code = getattr(r, "status_code", 200)
        if code in (403, 429):
            raise SiteError(f"{name} said {code} ({'blocked' if code == 403 else 'too many requests'})", blocked=True)
        if code == 404:
            raise SiteError(f"{name} said 404 (page not found: the site may have changed)")
        if code >= 400:
            raise SiteError(f"{name} said {code}")

    @staticmethod
    def check_page(text, name, marker):
        """Called when a page gave no listings: was it a bot check rather than a real empty search?"""
        if marker not in (text or "") and CHALLENGE.search((text or "")[:200000]):
            raise SiteError(f"{name} sent a 'prove you're human' page", blocked=True)


if os.environ.get("VF_OFFLINE"):  # tests: never touch the real sites
    class _Offline:
        def get(self, url, **kw):
            raise SiteError("offline test mode")

        post = get

    def session():  # noqa: F811
        return _Offline()

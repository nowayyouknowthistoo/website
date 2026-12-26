"""Settings from environment (.env). No secrets are hard-coded or committed."""
import os
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

EBAY_CLIENT_ID = os.getenv("EBAY_CLIENT_ID", "")
EBAY_CLIENT_SECRET = os.getenv("EBAY_CLIENT_SECRET", "")
EBAY_ENV = os.getenv("EBAY_ENV", "production")
EBAY_MARKETPLACE = os.getenv("EBAY_MARKETPLACE", "EBAY_US")
ETSY_API_KEY = os.getenv("ETSY_API_KEY", "")

_EBAY = {"production": "https://api.ebay.com", "sandbox": "https://api.sandbox.ebay.com"}
EBAY_BASE = _EBAY.get(EBAY_ENV, _EBAY["production"])
ETSY_BASE = "https://openapi.etsy.com/v3/application"

TIMEOUT = float(os.getenv("SEARCH_TIMEOUT", "6"))     # per-source seconds
CACHE_TTL = float(os.getenv("CACHE_TTL", "20"))       # seconds to reuse an identical query


def ebay_ready() -> bool:
    return bool(EBAY_CLIENT_ID and EBAY_CLIENT_SECRET)


def etsy_ready() -> bool:
    return bool(ETSY_API_KEY)

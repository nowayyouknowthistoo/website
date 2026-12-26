"""Shared test setup.

CRITICAL ordering notes:
- backend.config reads env vars at *import* time and derives EBAY_BASE from EBAY_ENV.
  So we must put test credentials into os.environ BEFORE importing any backend module.
  python-dotenv's load_dotenv(override=False) will then NOT clobber these values.
- backend.clients.ebay caches the OAuth token in a module global `_token`; we reset it
  between every test.
- backend.search keeps a module-global httpx client (`_client`) and a TTL cache (`_cache`);
  we reset/close both between every test.
"""
import json
import os
import pathlib

# --- set env BEFORE importing backend so config picks up test values at import time ---
os.environ["EBAY_CLIENT_ID"] = "test-ebay-id"
os.environ["EBAY_CLIENT_SECRET"] = "test-ebay-secret"
os.environ["EBAY_ENV"] = "production"          # -> EBAY_BASE = https://api.ebay.com
os.environ["EBAY_MARKETPLACE"] = "EBAY_US"
os.environ["ETSY_API_KEY"] = "test-etsy-key"
os.environ.setdefault("CACHE_TTL", "20")
os.environ.setdefault("SEARCH_TIMEOUT", "6")

import pytest  # noqa: E402
import pytest_asyncio  # noqa: E402

from backend import config  # noqa: E402
from backend import search as search_mod  # noqa: E402
from backend.clients import ebay as ebay_mod  # noqa: E402

FIXTURES = pathlib.Path(__file__).parent / "fixtures"

# Base URLs the clients actually hit (from config). respx routes point here.
EBAY_TOKEN_URL = f"{config.EBAY_BASE}/identity/v1/oauth2/token"
EBAY_SEARCH_URL = f"{config.EBAY_BASE}/buy/browse/v1/item_summary/search"
ETSY_SEARCH_URL = f"{config.ETSY_BASE}/listings/active"
ETSY_BATCH_URL = f"{config.ETSY_BASE}/listings/batch"


def load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


@pytest.fixture
def ebay_search_data():
    return load_fixture("ebay_search.json")


@pytest.fixture
def ebay_token_data():
    return load_fixture("ebay_token.json")


@pytest.fixture
def etsy_search_data():
    return load_fixture("etsy_search.json")


@pytest.fixture
def etsy_batch_data():
    return load_fixture("etsy_batch.json")


@pytest.fixture(autouse=True)
def _reset_global_state():
    """Reset every module-level cache the backend keeps, before and after each test."""
    def reset():
        ebay_mod._token["value"] = ""
        ebay_mod._token["exp"] = 0.0
        search_mod._cache.clear()
        search_mod._client = None
    reset()
    yield
    reset()


@pytest_asyncio.fixture(autouse=True)
async def _close_search_client():
    """Ensure the shared search client is closed after each test (no leaked sockets)."""
    yield
    await search_mod.aclose()

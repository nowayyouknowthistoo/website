"""Common shape every source is normalised into, so the frontend sees one schema."""
from dataclasses import dataclass, asdict
from typing import Optional


@dataclass
class Listing:
    source: str                      # "ebay" | "etsy"
    id: str
    title: str
    url: str
    price: Optional[float] = None
    currency: str = "USD"
    image: Optional[str] = None
    condition: Optional[str] = None
    seller: Optional[str] = None
    location: Optional[str] = None

    def dict(self) -> dict:
        return asdict(self)

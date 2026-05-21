"""Provider interface and exceptions.

A provider is a thin adapter over one vendor API. The base class implements
every call as "unsupported"; subclasses override only what they can serve.
"""

from __future__ import annotations

from backend.models.schemas import (
    CompanyProfile,
    EarningsEvent,
    OHLCVHistory,
    Quote,
)


class ProviderError(RuntimeError):
    """Raised when a provider call fails (network, rate limit, bad symbol)."""


class ProviderUnsupported(ProviderError):
    """Raised when a provider does not implement a particular call."""


class MarketDataProvider:
    """Base provider. Override the subset of methods a vendor supports."""

    #: Short identifier recorded on returned models (``source`` field).
    name: str = "base"

    def get_quote(self, ticker: str) -> Quote:
        raise ProviderUnsupported(f"{self.name} does not provide quotes")

    def get_candles(self, ticker: str, period: str, interval: str) -> OHLCVHistory:
        raise ProviderUnsupported(f"{self.name} does not provide candles")

    def get_profile(self, ticker: str) -> CompanyProfile:
        raise ProviderUnsupported(f"{self.name} does not provide profiles")

    def get_earnings(self, ticker: str) -> list[EarningsEvent]:
        raise ProviderUnsupported(f"{self.name} does not provide earnings")

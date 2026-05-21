"""Tests for MarketDataService orchestration and provider fallback."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from backend.models.schemas import CompanyProfile, Quote
from backend.services.market_data import MarketDataError, MarketDataService
from backend.services.providers.base import MarketDataProvider, ProviderError
from backend.utils.cache import clear_cache


def _quote(ticker: str, source: str, price: float = 100.0) -> Quote:
    return Quote(
        ticker=ticker.upper(),
        price=price,
        as_of=datetime.now(timezone.utc),
        source=source,
    )


class _FakeProvider(MarketDataProvider):
    """Configurable provider: returns a canned quote or raises."""

    def __init__(self, name: str, *, fails: bool = False) -> None:
        self.name = name
        self._fails = fails
        self.quote_calls = 0

    def get_quote(self, ticker: str) -> Quote:
        self.quote_calls += 1
        if self._fails:
            raise ProviderError(f"{self.name} is down")
        return _quote(ticker, self.name)

    def get_profile(self, ticker: str) -> CompanyProfile:
        if self._fails:
            raise ProviderError(f"{self.name} is down")
        return CompanyProfile(ticker=ticker.upper(), name="Fake Co", source=self.name)


@pytest.fixture(autouse=True)
def _clear_cache():
    clear_cache()
    yield
    clear_cache()


def _service() -> MarketDataService:
    """A service whose providers have been replaced with fakes."""
    service = MarketDataService.__new__(MarketDataService)
    service._settings = None  # type: ignore[attr-defined]
    service._providers = {}  # type: ignore[attr-defined]
    return service


def test_get_quote_prefers_finnhub_over_yfinance() -> None:
    service = _service()
    service._providers = {  # type: ignore[attr-defined]
        "finnhub": _FakeProvider("finnhub"),
        "yfinance": _FakeProvider("yfinance"),
    }
    quote = service.get_quote("AAPL")
    assert quote.source == "finnhub"


def test_get_quote_falls_back_when_the_preferred_provider_fails() -> None:
    service = _service()
    primary = _FakeProvider("finnhub", fails=True)
    fallback = _FakeProvider("yfinance")
    service._providers = {"finnhub": primary, "yfinance": fallback}  # type: ignore[attr-defined]

    quote = service.get_quote("MSFT")

    assert quote.source == "yfinance"
    assert primary.quote_calls == 1  # the failing provider was tried first
    assert fallback.quote_calls == 1


def test_get_quote_raises_when_every_provider_fails() -> None:
    service = _service()
    service._providers = {  # type: ignore[attr-defined]
        "finnhub": _FakeProvider("finnhub", fails=True),
        "yfinance": _FakeProvider("yfinance", fails=True),
    }
    with pytest.raises(MarketDataError):
        service.get_quote("NVDA")


def test_get_profile_returns_none_instead_of_raising() -> None:
    """Profile is supplementary; failure must not break a snapshot."""
    service = _service()
    service._providers = {  # type: ignore[attr-defined]
        "finnhub": _FakeProvider("finnhub", fails=True),
        "yfinance": _FakeProvider("yfinance", fails=True),
    }
    assert service.get_profile("AAPL") is None


def test_get_earnings_requires_a_finnhub_provider() -> None:
    service = _service()
    service._providers = {"yfinance": _FakeProvider("yfinance")}  # type: ignore[attr-defined]
    with pytest.raises(MarketDataError, match="Finnhub"):
        service.get_earnings("AAPL")

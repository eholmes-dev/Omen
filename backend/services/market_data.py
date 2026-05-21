"""Market data orchestration.

:class:`MarketDataService` fronts the individual providers, applying an ordered
fallback per call type and caching results to respect free-tier rate limits.
Provider roles (see the project plan):

* **yfinance**  — primary candles & profile (no API key required);
* **Finnhub**   — quotes, profile, earnings calendar (needs an API key);
* **Alpha Vantage** — daily-candle fallback only (needs an API key).
"""

from __future__ import annotations

from datetime import datetime, timezone

from backend.models.schemas import (
    CompanyProfile,
    EarningsEvent,
    EarningsResponse,
    OHLCVHistory,
    Quote,
    SectorOverview,
    SectorPerformance,
    StockSnapshot,
)
from backend.services.providers.base import (
    MarketDataProvider,
    ProviderError,
)
from backend.utils.cache import ttl_cache
from backend.utils.config import Settings, get_settings
from backend.utils.logging import get_logger

logger = get_logger(__name__)

# SPDR sector ETFs used as proxies for sector performance.
SECTOR_ETFS: dict[str, str] = {
    "Technology": "XLK",
    "Financials": "XLF",
    "Health Care": "XLV",
    "Energy": "XLE",
    "Industrials": "XLI",
    "Consumer Discretionary": "XLY",
    "Consumer Staples": "XLP",
    "Utilities": "XLU",
    "Materials": "XLB",
    "Real Estate": "XLRE",
    "Communication Services": "XLC",
}


class MarketDataError(RuntimeError):
    """Raised when no provider can satisfy a request."""


class MarketDataService:
    """Orchestrates market data providers with ordered fallback."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._providers: dict[str, MarketDataProvider] = {}
        self._build_providers()

    def _build_providers(self) -> None:
        from backend.services.providers.yfinance_provider import YFinanceProvider

        self._providers["yfinance"] = YFinanceProvider()

        if self._settings.has_finnhub:
            from backend.services.providers.finnhub_provider import FinnhubProvider

            try:
                self._providers["finnhub"] = FinnhubProvider(self._settings.finnhub_api_key)
            except ProviderError as exc:
                logger.warning("Finnhub provider unavailable: %s", exc)

        if self._settings.has_alphavantage:
            from backend.services.providers.alphavantage_provider import AlphaVantageProvider

            try:
                self._providers["alphavantage"] = AlphaVantageProvider(
                    self._settings.alphavantage_api_key
                )
            except ProviderError as exc:
                logger.warning("Alpha Vantage provider unavailable: %s", exc)

    def _ordered(self, *names: str) -> list[MarketDataProvider]:
        """Return the available providers among ``names``, in preference order."""
        return [self._providers[n] for n in names if n in self._providers]

    # --- Quotes --------------------------------------------------------
    @ttl_cache("market_data")
    def get_quote(self, ticker: str) -> Quote:
        providers = self._ordered("finnhub", "yfinance")
        return _first_success(
            providers, lambda p: p.get_quote(ticker), f"quote for {ticker}"
        )

    # --- Candles -------------------------------------------------------
    @ttl_cache("market_data")
    def get_candles(self, ticker: str, period: str = "6mo", interval: str = "1d") -> OHLCVHistory:
        providers = self._ordered("yfinance", "alphavantage")
        return _first_success(
            providers,
            lambda p: p.get_candles(ticker, period, interval),
            f"candles for {ticker}",
        )

    # --- Profile -------------------------------------------------------
    @ttl_cache("market_data")
    def get_profile(self, ticker: str) -> CompanyProfile | None:
        providers = self._ordered("finnhub", "yfinance")
        try:
            return _first_success(
                providers, lambda p: p.get_profile(ticker), f"profile for {ticker}"
            )
        except MarketDataError:
            # Profile is supplementary — absence should not fail a snapshot.
            logger.info("No profile available for %s", ticker)
            return None

    # --- Earnings ------------------------------------------------------
    @ttl_cache("market_data")
    def get_earnings(self, ticker: str) -> EarningsResponse:
        providers = self._ordered("finnhub")
        if not providers:
            raise MarketDataError(
                "Earnings data requires a Finnhub API key (FINNHUB_API_KEY)."
            )
        events: list[EarningsEvent] = _first_success(
            providers, lambda p: p.get_earnings(ticker), f"earnings for {ticker}"
        )
        return EarningsResponse(ticker=ticker.upper(), events=events, source="finnhub")

    # --- Composite snapshot -------------------------------------------
    def get_snapshot(self, ticker: str) -> StockSnapshot:
        quote = self.get_quote(ticker)
        profile = self.get_profile(ticker)
        return StockSnapshot(ticker=ticker.upper(), quote=quote, profile=profile)

    # --- Sector performance -------------------------------------------
    @ttl_cache("market_data")
    def get_sector_performance(self, period: str = "1mo") -> SectorOverview:
        sectors: list[SectorPerformance] = []
        for sector, etf in SECTOR_ETFS.items():
            change_pct: float | None = None
            last_close: float | None = None
            try:
                history = self.get_candles(etf, period=period, interval="1d")
                closes = [c.close for c in history.candles]
                if len(closes) >= 2 and closes[0]:
                    change_pct = (closes[-1] - closes[0]) / closes[0] * 100.0
                if closes:
                    last_close = closes[-1]
            except (MarketDataError, ProviderError) as exc:
                logger.warning("Sector %s (%s) unavailable: %s", sector, etf, exc)
            sectors.append(
                SectorPerformance(
                    sector=sector,
                    etf=etf,
                    change_percent=change_pct,
                    last_close=last_close,
                )
            )
        sectors.sort(key=lambda s: (s.change_percent is None, -(s.change_percent or 0.0)))
        return SectorOverview(
            as_of=datetime.now(timezone.utc),
            period=period,
            sectors=sectors,
            source="yfinance",
        )


def _first_success(providers, call, description: str):
    """Return the first successful provider call; raise if all fail."""
    if not providers:
        raise MarketDataError(f"No provider available for {description}")
    errors: list[str] = []
    for provider in providers:
        try:
            return call(provider)
        except ProviderError as exc:
            errors.append(f"{provider.name}: {exc}")
            logger.info("Provider %s failed for %s: %s", provider.name, description, exc)
    raise MarketDataError(f"All providers failed for {description} ({'; '.join(errors)})")


_service: MarketDataService | None = None


def get_market_data_service() -> MarketDataService:
    """Return the process-wide :class:`MarketDataService` singleton."""
    global _service
    if _service is None:
        _service = MarketDataService()
    return _service

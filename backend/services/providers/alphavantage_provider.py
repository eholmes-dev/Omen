"""Alpha Vantage provider — rate-limited daily-candle fallback.

The free tier is heavily rate limited (~25 requests/day), so this provider is
only used when yfinance fails. It supports daily candles only.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import requests

from backend.models.schemas import Candle, OHLCVHistory
from backend.services.providers.base import (
    MarketDataProvider,
    ProviderError,
    ProviderUnsupported,
)
from backend.utils.logging import get_logger

logger = get_logger(__name__)

_BASE_URL = "https://www.alphavantage.co/query"
_TIMEOUT = 15

# Approximate calendar-day span for each supported period string.
_PERIOD_DAYS: dict[str, int] = {
    "1mo": 31,
    "3mo": 93,
    "6mo": 186,
    "1y": 366,
    "2y": 732,
    "5y": 1830,
    "ytd": 366,
    "max": 100_000,
}


class AlphaVantageProvider(MarketDataProvider):
    """Wraps the Alpha Vantage ``TIME_SERIES_DAILY`` REST endpoint."""

    name = "alphavantage"

    def __init__(self, api_key: str) -> None:
        if not api_key:
            raise ProviderUnsupported("Alpha Vantage API key not configured")
        self._api_key = api_key

    def get_candles(self, ticker: str, period: str, interval: str) -> OHLCVHistory:
        if interval not in ("1d", "1day", "daily"):
            raise ProviderUnsupported(
                f"Alpha Vantage fallback supports daily candles only, got {interval!r}"
            )

        span_days = _PERIOD_DAYS.get(period, 186)
        output_size = "compact" if span_days <= 100 else "full"
        params = {
            "function": "TIME_SERIES_DAILY",
            "symbol": ticker.upper(),
            "outputsize": output_size,
            "apikey": self._api_key,
        }

        try:
            resp = requests.get(_BASE_URL, params=params, timeout=_TIMEOUT)
            resp.raise_for_status()
            payload = resp.json()
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(f"alphavantage request failed for {ticker}: {exc}") from exc

        # Alpha Vantage signals errors / throttling in the body, not the status.
        if "Time Series (Daily)" not in payload:
            reason = payload.get("Note") or payload.get("Information") or payload.get(
                "Error Message"
            ) or "unknown response"
            raise ProviderError(f"alphavantage returned no candles for {ticker}: {reason}")

        cutoff = datetime.now(timezone.utc).date() - timedelta(days=span_days)
        candles: list[Candle] = []
        for day, bar in payload["Time Series (Daily)"].items():
            try:
                bar_date = datetime.strptime(day, "%Y-%m-%d").date()
            except ValueError:
                continue
            if bar_date < cutoff:
                continue
            candles.append(
                Candle(
                    timestamp=datetime(bar_date.year, bar_date.month, bar_date.day,
                                       tzinfo=timezone.utc),
                    open=float(bar["1. open"]),
                    high=float(bar["2. high"]),
                    low=float(bar["3. low"]),
                    close=float(bar["4. close"]),
                    volume=float(bar["5. volume"]),
                )
            )

        if not candles:
            raise ProviderError(f"alphavantage returned no candles in range for {ticker}")

        candles.sort(key=lambda c: c.timestamp)
        return OHLCVHistory(
            ticker=ticker.upper(),
            period=period,
            interval="1d",
            candles=candles,
            source=self.name,
        )

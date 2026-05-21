"""Finnhub provider — quotes, company profile, and earnings calendar.

Requires ``FINNHUB_API_KEY``. The free tier covers quotes, ``company_profile2``,
and ``earnings_calendar`` but no longer serves stock candles, so candle calls
are intentionally left unsupported (yfinance handles those).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from backend.models.schemas import CompanyProfile, EarningsEvent, Quote
from backend.services.providers.base import (
    MarketDataProvider,
    ProviderError,
    ProviderUnsupported,
)
from backend.utils.logging import get_logger

logger = get_logger(__name__)

# Window for the earnings calendar lookup: recent past through near future.
_EARNINGS_LOOKBACK_DAYS = 120
_EARNINGS_LOOKAHEAD_DAYS = 120


class FinnhubProvider(MarketDataProvider):
    """Wraps the ``finnhub-python`` client."""

    name = "finnhub"

    def __init__(self, api_key: str) -> None:
        if not api_key:
            raise ProviderUnsupported("Finnhub API key not configured")
        self._api_key = api_key
        self.__client = None

    @property
    def _client(self):
        if self.__client is None:
            import finnhub

            self.__client = finnhub.Client(api_key=self._api_key)
        return self.__client

    def get_quote(self, ticker: str) -> Quote:
        try:
            data = self._client.quote(ticker.upper())
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(f"finnhub quote failed for {ticker}: {exc}") from exc

        price = data.get("c")
        if not price:  # 0 or None means no data for the symbol
            raise ProviderError(f"finnhub returned no price for {ticker}")

        ts = data.get("t")
        as_of = (
            datetime.fromtimestamp(ts, tz=timezone.utc)
            if ts
            else datetime.now(timezone.utc)
        )
        return Quote(
            ticker=ticker.upper(),
            price=float(price),
            change=_float(data.get("d")),
            change_percent=_float(data.get("dp")),
            open=_float(data.get("o")),
            high=_float(data.get("h")),
            low=_float(data.get("l")),
            previous_close=_float(data.get("pc")),
            volume=None,
            currency="USD",
            as_of=as_of,
            source=self.name,
        )

    def get_profile(self, ticker: str) -> CompanyProfile:
        try:
            data = self._client.company_profile2(symbol=ticker.upper())
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(f"finnhub profile failed for {ticker}: {exc}") from exc

        if not data:
            raise ProviderError(f"finnhub returned no profile for {ticker}")

        market_cap = _float(data.get("marketCapitalization"))
        # Finnhub reports market cap in millions.
        if market_cap is not None:
            market_cap *= 1_000_000

        return CompanyProfile(
            ticker=ticker.upper(),
            name=data.get("name"),
            exchange=data.get("exchange"),
            industry=data.get("finnhubIndustry"),
            sector=data.get("finnhubIndustry"),
            market_cap=market_cap,
            country=data.get("country"),
            website=data.get("weburl"),
            logo=data.get("logo"),
            source=self.name,
        )

    def get_earnings(self, ticker: str) -> list[EarningsEvent]:
        today = date.today()
        start = today - timedelta(days=_EARNINGS_LOOKBACK_DAYS)
        end = today + timedelta(days=_EARNINGS_LOOKAHEAD_DAYS)
        try:
            data = self._client.earnings_calendar(
                _from=start.isoformat(),
                to=end.isoformat(),
                symbol=ticker.upper(),
            )
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(f"finnhub earnings failed for {ticker}: {exc}") from exc

        events: list[EarningsEvent] = []
        for item in (data or {}).get("earningsCalendar", []):
            raw_date = item.get("date")
            if not raw_date:
                continue
            try:
                event_date = date.fromisoformat(raw_date)
            except ValueError:
                continue
            events.append(
                EarningsEvent(
                    ticker=ticker.upper(),
                    date=event_date,
                    hour=item.get("hour") or None,
                    eps_estimate=_float(item.get("epsEstimate")),
                    eps_actual=_float(item.get("epsActual")),
                    revenue_estimate=_float(item.get("revenueEstimate")),
                    revenue_actual=_float(item.get("revenueActual")),
                )
            )
        events.sort(key=lambda e: e.date)
        return events


def _float(value: object) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None

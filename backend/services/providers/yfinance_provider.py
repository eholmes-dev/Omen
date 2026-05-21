"""yfinance provider — primary source for candles and profile (no API key)."""

from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd

from backend.models.schemas import Candle, CompanyProfile, OHLCVHistory, Quote
from backend.services.providers.base import MarketDataProvider, ProviderError
from backend.utils.logging import get_logger

logger = get_logger(__name__)


class YFinanceProvider(MarketDataProvider):
    """Wraps the ``yfinance`` library."""

    name = "yfinance"

    def _ticker(self, ticker: str):
        import yfinance as yf

        return yf.Ticker(ticker)

    def get_candles(self, ticker: str, period: str, interval: str) -> OHLCVHistory:
        try:
            df = self._ticker(ticker).history(period=period, interval=interval, auto_adjust=True)
        except Exception as exc:  # noqa: BLE001 - normalise any vendor error
            raise ProviderError(f"yfinance history failed for {ticker}: {exc}") from exc

        if df is None or df.empty:
            raise ProviderError(f"yfinance returned no candles for {ticker}")

        candles = [
            Candle(
                timestamp=idx.to_pydatetime(),
                open=float(row["Open"]),
                high=float(row["High"]),
                low=float(row["Low"]),
                close=float(row["Close"]),
                volume=float(row["Volume"]),
            )
            for idx, row in df.iterrows()
            if not pd.isna(row["Close"])
        ]
        return OHLCVHistory(
            ticker=ticker.upper(),
            period=period,
            interval=interval,
            candles=candles,
            source=self.name,
        )

    def get_quote(self, ticker: str) -> Quote:
        try:
            fast = self._ticker(ticker).fast_info
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(f"yfinance quote failed for {ticker}: {exc}") from exc

        price = _attr(fast, "last_price")
        if price is None:
            raise ProviderError(f"yfinance returned no price for {ticker}")
        prev = _attr(fast, "previous_close")
        change = price - prev if prev is not None else None
        change_pct = (change / prev * 100.0) if (change is not None and prev) else None

        return Quote(
            ticker=ticker.upper(),
            price=float(price),
            change=change,
            change_percent=change_pct,
            open=_attr(fast, "open"),
            high=_attr(fast, "day_high"),
            low=_attr(fast, "day_low"),
            previous_close=prev,
            volume=_int(_attr(fast, "last_volume")),
            currency=_attr(fast, "currency") or "USD",
            as_of=datetime.now(timezone.utc),
            source=self.name,
        )

    def get_profile(self, ticker: str) -> CompanyProfile:
        try:
            info = self._ticker(ticker).info or {}
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(f"yfinance profile failed for {ticker}: {exc}") from exc

        if not info:
            raise ProviderError(f"yfinance returned no profile for {ticker}")

        return CompanyProfile(
            ticker=ticker.upper(),
            name=info.get("longName") or info.get("shortName"),
            exchange=info.get("exchange"),
            sector=info.get("sector"),
            industry=info.get("industry"),
            market_cap=_float(info.get("marketCap")),
            country=info.get("country"),
            website=info.get("website"),
            logo=info.get("logo_url"),
            source=self.name,
        )


def _attr(obj: object, name: str):
    """Safely read an attribute from yfinance's FastInfo (best effort)."""
    try:
        value = getattr(obj, name)
    except Exception:  # noqa: BLE001
        return None
    return value


def _float(value: object) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _int(value: object) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None

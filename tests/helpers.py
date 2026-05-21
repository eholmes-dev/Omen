"""Shared test helpers — synthetic candle/history builders."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta, timezone

from backend.models.schemas import Candle, OHLCVHistory


def make_candles(closes: Sequence[float], volumes: Sequence[float] | None = None) -> list[Candle]:
    """Build a list of daily candles from a close-price series.

    Open/high/low are derived deterministically from each close so the bars are
    internally consistent (high >= everything, low <= everything).
    """
    start = datetime(2024, 1, 1, tzinfo=timezone.utc)
    vols = list(volumes) if volumes is not None else [1_000_000.0] * len(closes)
    candles: list[Candle] = []
    for i, close in enumerate(closes):
        close = float(close)
        candles.append(
            Candle(
                timestamp=start + timedelta(days=i),
                open=close,
                high=close * 1.01,
                low=close * 0.99,
                close=close,
                volume=float(vols[i]),
            )
        )
    return candles


def make_history(
    closes: Sequence[float],
    volumes: Sequence[float] | None = None,
    ticker: str = "TEST",
) -> OHLCVHistory:
    """Build an :class:`OHLCVHistory` from a close-price series."""
    return OHLCVHistory(
        ticker=ticker,
        period="1y",
        interval="1d",
        candles=make_candles(closes, volumes),
        source="test",
    )

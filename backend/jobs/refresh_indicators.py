"""Refresh job: compute technical indicators for the watchlist and persist them.

Run directly::

    python -m backend.jobs.refresh_indicators
"""

from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd

from backend.analysis.indicators import compute_indicator_set, derive_signals
from backend.services.market_data import MarketDataError, get_market_data_service
from backend.storage import get_storage
from backend.utils.config import get_settings
from backend.utils.logging import configure_logging, get_logger

logger = get_logger(__name__)


def run() -> str | None:
    """Compute indicators for every watchlist ticker and store a Parquet snapshot.

    Returns the storage key written, or ``None`` if nothing was computed.
    """
    settings = get_settings()
    service = get_market_data_service()
    storage = get_storage()

    rows: list[dict] = []
    for ticker in settings.default_watchlist:
        try:
            history = service.get_candles(ticker, period="1y", interval="1d")
        except MarketDataError as exc:
            logger.warning("Indicator refresh skipped %s: %s", ticker, exc)
            continue
        if not history.candles:
            logger.warning("Indicator refresh skipped %s: no candles", ticker)
            continue

        indicators = compute_indicator_set(history)
        last = history.candles[-1]
        signals = derive_signals(indicators, last.close)
        rows.append(
            {
                "ticker": ticker.upper(),
                "as_of": last.timestamp,
                "last_close": last.close,
                "candles_used": len(history.candles),
                **indicators.model_dump(),
                "signal_rsi": signals.rsi,
                "signal_macd": signals.macd,
                "signal_trend": signals.trend,
                "signal_bollinger": signals.bollinger,
                "signal_volume": signals.volume,
            }
        )

    if not rows:
        logger.error("Indicator refresh produced no rows; nothing stored.")
        return None

    now = datetime.now(timezone.utc)
    key = f"indicators/{now:%Y-%m-%d}/{now:%H%M%S}.parquet"
    storage.write_parquet(key, pd.DataFrame(rows))
    logger.info("Indicator refresh stored %d rows -> %s", len(rows), key)
    return key


if __name__ == "__main__":  # pragma: no cover
    configure_logging(get_settings().log_level)
    run()

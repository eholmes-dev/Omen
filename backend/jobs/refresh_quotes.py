"""Refresh job: pull quotes for the watchlist and persist a Parquet snapshot.

Run directly::

    python -m backend.jobs.refresh_quotes
"""

from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd

from backend.services.market_data import MarketDataError, get_market_data_service
from backend.storage import get_storage
from backend.utils.config import get_settings
from backend.utils.logging import configure_logging, get_logger

logger = get_logger(__name__)


def run() -> str | None:
    """Fetch quotes for every watchlist ticker and store one Parquet snapshot.

    Returns the storage key written, or ``None`` if no quotes were obtained.
    """
    settings = get_settings()
    service = get_market_data_service()
    storage = get_storage()

    rows: list[dict] = []
    for ticker in settings.default_watchlist:
        try:
            quote = service.get_quote(ticker)
            rows.append(quote.model_dump())
        except MarketDataError as exc:
            logger.warning("Quote refresh skipped %s: %s", ticker, exc)

    if not rows:
        logger.error("Quote refresh produced no rows; nothing stored.")
        return None

    now = datetime.now(timezone.utc)
    key = f"quotes/{now:%Y-%m-%d}/{now:%H%M%S}.parquet"
    storage.write_parquet(key, pd.DataFrame(rows))
    logger.info("Quote refresh stored %d quotes -> %s", len(rows), key)
    return key


if __name__ == "__main__":  # pragma: no cover
    configure_logging(get_settings().log_level)
    run()

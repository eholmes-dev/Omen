"""``/stocks`` routes — quotes, history, indicators, and earnings.

Handlers are defined as ``def`` (not ``async def``) on purpose: the provider
SDKs are blocking, so FastAPI runs these in its threadpool.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path, Query

from backend.analysis.indicators import compute_indicator_set, derive_signals
from backend.api.dependencies import market_data_service
from backend.models.schemas import (
    EarningsResponse,
    IndicatorResponse,
    OHLCVHistory,
    StockSnapshot,
)
from backend.services.market_data import MarketDataError, MarketDataService

router = APIRouter(prefix="/stocks", tags=["stocks"])

_TickerPath = Path(description="Stock ticker symbol, e.g. AAPL", min_length=1, max_length=12)


@router.get("/{ticker}", response_model=StockSnapshot, summary="Latest quote + profile")
def get_stock(
    ticker: str = _TickerPath,
    service: MarketDataService = Depends(market_data_service),
) -> StockSnapshot:
    """Return the latest quote and company profile for ``ticker``."""
    try:
        return service.get_snapshot(ticker)
    except MarketDataError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get(
    "/{ticker}/history",
    response_model=OHLCVHistory,
    summary="Historical OHLCV candles",
)
def get_history(
    ticker: str = _TickerPath,
    period: str = Query("6mo", description="Look-back window, e.g. 1mo, 6mo, 1y, 5y"),
    interval: str = Query("1d", description="Candle interval, e.g. 1d, 1wk, 1mo"),
    service: MarketDataService = Depends(market_data_service),
) -> OHLCVHistory:
    """Return historical candles for ``ticker``."""
    try:
        return service.get_candles(ticker, period=period, interval=interval)
    except MarketDataError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get(
    "/{ticker}/indicators",
    response_model=IndicatorResponse,
    summary="Technical indicators + deterministic signal flags",
)
def get_indicators(
    ticker: str = _TickerPath,
    period: str = Query("1y", description="History window used for the computation"),
    service: MarketDataService = Depends(market_data_service),
) -> IndicatorResponse:
    """Compute technical indicators and rule-based signal flags for ``ticker``.

    A one-year window is requested by default so the 200-day moving average can
    be computed.
    """
    try:
        history = service.get_candles(ticker, period=period, interval="1d")
    except MarketDataError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    if not history.candles:
        raise HTTPException(status_code=404, detail=f"No candle data for {ticker}")

    indicators = compute_indicator_set(history)
    last_candle = history.candles[-1]
    signals = derive_signals(indicators, last_candle.close)

    return IndicatorResponse(
        ticker=ticker.upper(),
        as_of=last_candle.timestamp,
        last_close=last_candle.close,
        candles_used=len(history.candles),
        indicators=indicators,
        signals=signals,
    )


@router.get(
    "/{ticker}/earnings",
    response_model=EarningsResponse,
    summary="Upcoming and recent earnings events",
)
def get_earnings(
    ticker: str = _TickerPath,
    service: MarketDataService = Depends(market_data_service),
) -> EarningsResponse:
    """Return recent and upcoming earnings events for ``ticker``.

    Requires a Finnhub API key; returns HTTP 503 if one is not configured.
    """
    try:
        return service.get_earnings(ticker)
    except MarketDataError as exc:
        message = str(exc)
        status = 503 if "Finnhub API key" in message else 404
        raise HTTPException(status_code=status, detail=message) from exc

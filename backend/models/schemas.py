"""Pydantic schemas for market data, indicators, and API responses.

These types form the contract between the service layer and the API. They are
intentionally provider-agnostic — providers normalise their raw payloads into
these models so the rest of the system never sees vendor-specific shapes.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

DISCLAIMER = "Informational only — not financial advice."

# --- Signal vocabularies (deterministic; no price predictions) ---
RsiSignal = Literal["overbought", "oversold", "neutral"]
MacdSignal = Literal["bullish", "bearish", "neutral"]
TrendSignal = Literal["uptrend", "downtrend", "sideways"]
BollingerPosition = Literal["above_upper", "below_lower", "within_bands"]
VolumeSignal = Literal["high", "normal", "low"]


# --- Quotes & profile ---
class Quote(BaseModel):
    """A point-in-time price quote."""

    ticker: str
    price: float
    change: Optional[float] = None
    change_percent: Optional[float] = None
    open: Optional[float] = None
    high: Optional[float] = None
    low: Optional[float] = None
    previous_close: Optional[float] = None
    volume: Optional[int] = None
    currency: str = "USD"
    as_of: datetime
    source: str


class CompanyProfile(BaseModel):
    """Static company metadata."""

    ticker: str
    name: Optional[str] = None
    exchange: Optional[str] = None
    sector: Optional[str] = None
    industry: Optional[str] = None
    market_cap: Optional[float] = None
    country: Optional[str] = None
    website: Optional[str] = None
    logo: Optional[str] = None
    source: Optional[str] = None


class StockSnapshot(BaseModel):
    """Combined response for ``GET /stocks/{ticker}``."""

    ticker: str
    quote: Quote
    profile: Optional[CompanyProfile] = None
    disclaimer: str = DISCLAIMER


# --- Historical candles ---
class Candle(BaseModel):
    """A single OHLCV bar."""

    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float


class OHLCVHistory(BaseModel):
    """Response for ``GET /stocks/{ticker}/history``."""

    ticker: str
    period: str
    interval: str
    candles: list[Candle]
    source: str


# --- Technical indicators ---
class IndicatorSet(BaseModel):
    """Computed indicator values. Any field may be ``None`` when there is not
    enough history to compute it."""

    rsi_14: Optional[float] = None
    macd: Optional[float] = None
    macd_signal: Optional[float] = None
    macd_histogram: Optional[float] = None
    sma_20: Optional[float] = None
    sma_50: Optional[float] = None
    sma_200: Optional[float] = None
    ema_12: Optional[float] = None
    ema_26: Optional[float] = None
    bollinger_upper: Optional[float] = None
    bollinger_middle: Optional[float] = None
    bollinger_lower: Optional[float] = None
    relative_volume: Optional[float] = None
    momentum_10d_pct: Optional[float] = None
    volatility_annualized_pct: Optional[float] = None


class SignalFlags(BaseModel):
    """Deterministic, rule-based interpretations of the indicator set."""

    rsi: RsiSignal = "neutral"
    macd: MacdSignal = "neutral"
    trend: TrendSignal = "sideways"
    bollinger: BollingerPosition = "within_bands"
    volume: VolumeSignal = "normal"
    notes: list[str] = Field(default_factory=list)


class IndicatorResponse(BaseModel):
    """Response for ``GET /stocks/{ticker}/indicators``."""

    ticker: str
    as_of: datetime
    last_close: float
    candles_used: int
    indicators: IndicatorSet
    signals: SignalFlags
    disclaimer: str = DISCLAIMER


# --- Earnings ---
class EarningsEvent(BaseModel):
    """A single scheduled or reported earnings event."""

    ticker: str
    date: date
    hour: Optional[str] = None  # "bmo", "amc", "dmh", or None
    eps_estimate: Optional[float] = None
    eps_actual: Optional[float] = None
    revenue_estimate: Optional[float] = None
    revenue_actual: Optional[float] = None


class EarningsResponse(BaseModel):
    """Response for ``GET /stocks/{ticker}/earnings``."""

    ticker: str
    events: list[EarningsEvent]
    source: str
    disclaimer: str = DISCLAIMER


# --- Sectors ---
class SectorPerformance(BaseModel):
    """Performance of one sector, proxied by its SPDR sector ETF."""

    sector: str
    etf: str
    change_percent: Optional[float] = None
    last_close: Optional[float] = None


class SectorOverview(BaseModel):
    """Response for ``GET /market/sectors``."""

    as_of: datetime
    period: str
    sectors: list[SectorPerformance]
    source: str
    disclaimer: str = DISCLAIMER

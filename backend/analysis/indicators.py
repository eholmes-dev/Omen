"""Technical indicator engine.

Pure, deterministic functions over OHLCV data — no randomness, no forecasting.
The engine reports *what the data shows* (RSI, MACD, moving averages, Bollinger
Bands, relative volume, momentum, volatility) and a small set of rule-based
signal flags. It never predicts prices; that boundary is intentional (see the
project's "deterministic analytics drive the system" principle).

Trading-day constants:

* ``TRADING_DAYS_PER_YEAR`` — used to annualise volatility.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np
import pandas as pd

from backend.models.schemas import Candle, IndicatorSet, OHLCVHistory, SignalFlags

TRADING_DAYS_PER_YEAR = 252

# Indicator windows.
RSI_WINDOW = 14
BOLLINGER_WINDOW = 20
BOLLINGER_STD = 2
RELATIVE_VOLUME_WINDOW = 20
MOMENTUM_WINDOW = 10
VOLATILITY_WINDOW = 30

# Signal thresholds.
RSI_OVERBOUGHT = 70.0
RSI_OVERSOLD = 30.0
HIGH_VOLUME = 1.5
LOW_VOLUME = 0.5


def candles_to_dataframe(candles: Sequence[Candle]) -> pd.DataFrame:
    """Convert candle models into a time-indexed OHLCV DataFrame."""
    if not candles:
        return pd.DataFrame(columns=["open", "high", "low", "close", "volume"])
    frame = pd.DataFrame(
        {
            "timestamp": [c.timestamp for c in candles],
            "open": [c.open for c in candles],
            "high": [c.high for c in candles],
            "low": [c.low for c in candles],
            "close": [c.close for c in candles],
            "volume": [c.volume for c in candles],
        }
    )
    frame = frame.set_index("timestamp").sort_index()
    return frame


def _last(series: pd.Series) -> float | None:
    """Return the last finite value of a series, or ``None``."""
    if series is None or len(series) == 0:
        return None
    value = series.iloc[-1]
    if value is None or (isinstance(value, float) and not math.isfinite(value)):
        return None
    return float(value)


def rsi(close: pd.Series, window: int = RSI_WINDOW) -> float | None:
    """Relative Strength Index of the most recent bar."""
    from ta.momentum import RSIIndicator

    if len(close) < window + 1:
        return None
    return _last(RSIIndicator(close=close, window=window).rsi())


def macd(close: pd.Series) -> tuple[float | None, float | None, float | None]:
    """MACD line, signal line, and histogram for the most recent bar."""
    from ta.trend import MACD

    if len(close) < 35:  # 26-period EMA + 9-period signal need history
        return None, None, None
    indicator = MACD(close=close)
    return (
        _last(indicator.macd()),
        _last(indicator.macd_signal()),
        _last(indicator.macd_diff()),
    )


def sma(close: pd.Series, window: int) -> float | None:
    """Simple moving average of the most recent bar."""
    from ta.trend import SMAIndicator

    if len(close) < window:
        return None
    return _last(SMAIndicator(close=close, window=window).sma_indicator())


def ema(close: pd.Series, window: int) -> float | None:
    """Exponential moving average of the most recent bar."""
    from ta.trend import EMAIndicator

    if len(close) < window:
        return None
    return _last(EMAIndicator(close=close, window=window).ema_indicator())


def bollinger_bands(
    close: pd.Series, window: int = BOLLINGER_WINDOW, std: int = BOLLINGER_STD
) -> tuple[float | None, float | None, float | None]:
    """Upper, middle, and lower Bollinger Bands for the most recent bar."""
    from ta.volatility import BollingerBands

    if len(close) < window:
        return None, None, None
    bands = BollingerBands(close=close, window=window, window_dev=std)
    return (
        _last(bands.bollinger_hband()),
        _last(bands.bollinger_mavg()),
        _last(bands.bollinger_lband()),
    )


def relative_volume(volume: pd.Series, window: int = RELATIVE_VOLUME_WINDOW) -> float | None:
    """Latest volume divided by its trailing average (1.0 == average)."""
    if len(volume) < window + 1:
        return None
    avg = volume.iloc[-(window + 1):-1].mean()
    if not avg:
        return None
    return float(volume.iloc[-1] / avg)


def momentum(close: pd.Series, window: int = MOMENTUM_WINDOW) -> float | None:
    """Percentage price change over ``window`` bars."""
    if len(close) < window + 1:
        return None
    past = close.iloc[-(window + 1)]
    if not past:
        return None
    return float((close.iloc[-1] / past - 1.0) * 100.0)


def volatility(close: pd.Series, window: int = VOLATILITY_WINDOW) -> float | None:
    """Annualised volatility (%) from trailing daily returns."""
    if len(close) < window + 1:
        return None
    returns = close.pct_change().dropna().iloc[-window:]
    if returns.empty:
        return None
    daily_std = float(returns.std())
    return daily_std * math.sqrt(TRADING_DAYS_PER_YEAR) * 100.0


def compute_indicator_set(history: OHLCVHistory) -> IndicatorSet:
    """Compute the full :class:`IndicatorSet` from a candle history."""
    df = candles_to_dataframe(history.candles)
    if df.empty:
        return IndicatorSet()

    close = df["close"].astype(float)
    volume = df["volume"].astype(float)

    macd_line, macd_sig, macd_hist = macd(close)
    bb_upper, bb_mid, bb_lower = bollinger_bands(close)

    return IndicatorSet(
        rsi_14=rsi(close),
        macd=macd_line,
        macd_signal=macd_sig,
        macd_histogram=macd_hist,
        sma_20=sma(close, 20),
        sma_50=sma(close, 50),
        sma_200=sma(close, 200),
        ema_12=ema(close, 12),
        ema_26=ema(close, 26),
        bollinger_upper=bb_upper,
        bollinger_middle=bb_mid,
        bollinger_lower=bb_lower,
        relative_volume=relative_volume(volume),
        momentum_10d_pct=momentum(close),
        volatility_annualized_pct=volatility(close),
    )


def derive_signals(indicators: IndicatorSet, last_close: float) -> SignalFlags:
    """Translate indicator values into deterministic, rule-based flags.

    These are descriptive interpretations of the data — not recommendations or
    price predictions.
    """
    flags = SignalFlags()
    notes: list[str] = []

    # RSI
    if indicators.rsi_14 is not None:
        if indicators.rsi_14 >= RSI_OVERBOUGHT:
            flags.rsi = "overbought"
            notes.append(f"RSI {indicators.rsi_14:.0f} is in overbought territory.")
        elif indicators.rsi_14 <= RSI_OVERSOLD:
            flags.rsi = "oversold"
            notes.append(f"RSI {indicators.rsi_14:.0f} is in oversold territory.")

    # MACD
    if indicators.macd_histogram is not None:
        if indicators.macd_histogram > 0:
            flags.macd = "bullish"
            notes.append("MACD histogram is positive (MACD above its signal line).")
        elif indicators.macd_histogram < 0:
            flags.macd = "bearish"
            notes.append("MACD histogram is negative (MACD below its signal line).")

    # Trend — price relative to the 50- and 200-day moving averages.
    sma_50, sma_200 = indicators.sma_50, indicators.sma_200
    if sma_50 is not None and sma_200 is not None:
        if last_close > sma_50 > sma_200:
            flags.trend = "uptrend"
            notes.append("Price is above the 50-day SMA, which is above the 200-day SMA.")
        elif last_close < sma_50 < sma_200:
            flags.trend = "downtrend"
            notes.append("Price is below the 50-day SMA, which is below the 200-day SMA.")

    # Bollinger position
    if indicators.bollinger_upper is not None and indicators.bollinger_lower is not None:
        if last_close > indicators.bollinger_upper:
            flags.bollinger = "above_upper"
            notes.append("Price closed above the upper Bollinger Band.")
        elif last_close < indicators.bollinger_lower:
            flags.bollinger = "below_lower"
            notes.append("Price closed below the lower Bollinger Band.")

    # Relative volume
    if indicators.relative_volume is not None:
        if indicators.relative_volume >= HIGH_VOLUME:
            flags.volume = "high"
            notes.append(
                f"Volume is {indicators.relative_volume:.1f}x its 20-day average."
            )
        elif indicators.relative_volume <= LOW_VOLUME:
            flags.volume = "low"
            notes.append(
                f"Volume is only {indicators.relative_volume:.1f}x its 20-day average."
            )

    flags.notes = notes
    return flags


__all__ = [
    "candles_to_dataframe",
    "compute_indicator_set",
    "derive_signals",
    "rsi",
    "macd",
    "sma",
    "ema",
    "bollinger_bands",
    "relative_volume",
    "momentum",
    "volatility",
]

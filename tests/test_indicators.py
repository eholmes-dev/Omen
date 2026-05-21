"""Unit tests for the deterministic indicator engine."""

from __future__ import annotations

import pandas as pd
import pytest

from backend.analysis.indicators import (
    bollinger_bands,
    candles_to_dataframe,
    compute_indicator_set,
    derive_signals,
    ema,
    momentum,
    relative_volume,
    rsi,
    sma,
    volatility,
)
from backend.models.schemas import IndicatorSet
from tests.helpers import make_history


def test_rsi_of_pure_uptrend_is_maximal() -> None:
    """A strictly rising series has only gains, so RSI pins near 100."""
    close = pd.Series([float(x) for x in range(1, 41)])
    assert rsi(close) is not None
    assert rsi(close) > 99.0


def test_rsi_returns_none_without_enough_history() -> None:
    assert rsi(pd.Series([1.0, 2.0, 3.0])) is None


def test_sma_and_ema_of_constant_series_equal_the_constant() -> None:
    close = pd.Series([50.0] * 60)
    assert sma(close, 20) == 50.0
    assert ema(close, 20) == 50.0


def test_sma_returns_none_when_window_exceeds_history() -> None:
    assert sma(pd.Series([1.0, 2.0]), 20) is None


def test_momentum_is_the_percentage_change_over_the_window() -> None:
    # 11 points: first 100, last 110 -> 10-bar momentum is +10%.
    close = pd.Series([100.0] + [105.0] * 9 + [110.0])
    assert momentum(close, window=10) == pytest.approx(10.0)


def test_relative_volume_detects_a_volume_spike() -> None:
    # 20 baseline bars at 100, final bar at 200 -> 2x average.
    volume = pd.Series([100.0] * 20 + [200.0])
    assert relative_volume(volume, window=20) == 2.0


def test_bollinger_middle_band_equals_the_sma() -> None:
    close = pd.Series([float(x) for x in range(1, 51)])
    upper, middle, lower = bollinger_bands(close, window=20)
    assert upper is not None and lower is not None
    assert middle == sma(close, 20)
    assert upper > middle > lower


def test_volatility_is_zero_for_a_flat_series_and_positive_otherwise() -> None:
    flat = pd.Series([100.0] * 60)
    assert volatility(flat) == 0.0

    varying = pd.Series([100.0 + (x % 5) for x in range(60)])
    vol = volatility(varying)
    assert vol is not None and vol > 0.0


def test_compute_indicator_set_populates_long_horizon_indicators() -> None:
    history = make_history([100.0 + i * 0.5 for i in range(260)])
    indicators = compute_indicator_set(history)
    assert isinstance(indicators, IndicatorSet)
    assert indicators.sma_200 is not None
    assert indicators.rsi_14 is not None
    assert indicators.macd is not None


def test_compute_indicator_set_handles_empty_history() -> None:
    history = make_history([])
    assert compute_indicator_set(history) == IndicatorSet()


def test_candles_to_dataframe_of_empty_input_is_empty() -> None:
    assert candles_to_dataframe([]).empty


def test_derive_signals_reads_an_overbought_uptrend() -> None:
    indicators = IndicatorSet(
        rsi_14=82.0,
        macd_histogram=1.5,
        sma_50=110.0,
        sma_200=90.0,
        bollinger_upper=125.0,
        bollinger_lower=95.0,
        relative_volume=2.4,
    )
    signals = derive_signals(indicators, last_close=130.0)
    assert signals.rsi == "overbought"
    assert signals.macd == "bullish"
    assert signals.trend == "uptrend"
    assert signals.bollinger == "above_upper"
    assert signals.volume == "high"
    assert signals.notes  # human-readable notes were generated


def test_derive_signals_reads_an_oversold_downtrend() -> None:
    indicators = IndicatorSet(
        rsi_14=18.0,
        macd_histogram=-0.8,
        sma_50=80.0,
        sma_200=100.0,
        bollinger_upper=95.0,
        bollinger_lower=70.0,
        relative_volume=0.3,
    )
    signals = derive_signals(indicators, last_close=65.0)
    assert signals.rsi == "oversold"
    assert signals.macd == "bearish"
    assert signals.trend == "downtrend"
    assert signals.bollinger == "below_lower"
    assert signals.volume == "low"


def test_derive_signals_defaults_to_neutral_when_data_is_missing() -> None:
    signals = derive_signals(IndicatorSet(), last_close=100.0)
    assert signals.rsi == "neutral"
    assert signals.macd == "neutral"
    assert signals.trend == "sideways"
    assert signals.bollinger == "within_bands"
    assert signals.volume == "normal"

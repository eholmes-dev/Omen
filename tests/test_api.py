"""API smoke tests using FastAPI's TestClient with the service layer mocked."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest
from fastapi.testclient import TestClient

from backend.api.dependencies import market_data_service
from backend.api.main import app
from backend.models.schemas import (
    CompanyProfile,
    EarningsEvent,
    EarningsResponse,
    Quote,
    SectorOverview,
    SectorPerformance,
    StockSnapshot,
)
from backend.services.market_data import MarketDataError
from tests.helpers import make_history


class FakeMarketData:
    """Stand-in for MarketDataService returning deterministic data."""

    def get_snapshot(self, ticker: str) -> StockSnapshot:
        return StockSnapshot(
            ticker=ticker.upper(),
            quote=Quote(
                ticker=ticker.upper(),
                price=190.5,
                change=2.5,
                change_percent=1.3,
                as_of=datetime.now(timezone.utc),
                source="finnhub",
            ),
            profile=CompanyProfile(ticker=ticker.upper(), name="Fake Corp", source="finnhub"),
        )

    def get_candles(self, ticker: str, period: str = "6mo", interval: str = "1d"):
        return make_history([100.0 + i * 0.5 for i in range(260)], ticker=ticker.upper())

    def get_earnings(self, ticker: str) -> EarningsResponse:
        return EarningsResponse(
            ticker=ticker.upper(),
            events=[
                EarningsEvent(
                    ticker=ticker.upper(),
                    date=date(2026, 7, 30),
                    hour="amc",
                    eps_estimate=2.1,
                )
            ],
            source="finnhub",
        )

    def get_sector_performance(self, period: str = "1mo") -> SectorOverview:
        return SectorOverview(
            as_of=datetime.now(timezone.utc),
            period=period,
            sectors=[SectorPerformance(sector="Technology", etf="XLK", change_percent=3.2)],
            source="yfinance",
        )


@pytest.fixture
def client() -> TestClient:
    app.dependency_overrides[market_data_service] = lambda: FakeMarketData()
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_health(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_root_carries_the_disclaimer(client: TestClient) -> None:
    resp = client.get("/")
    assert resp.status_code == 200
    assert "not financial advice" in resp.json()["disclaimer"].lower()


def test_get_stock(client: TestClient) -> None:
    resp = client.get("/stocks/AAPL")
    assert resp.status_code == 200
    body = resp.json()
    assert body["ticker"] == "AAPL"
    assert body["quote"]["price"] == 190.5
    assert body["profile"]["name"] == "Fake Corp"


def test_get_history(client: TestClient) -> None:
    resp = client.get("/stocks/AAPL/history?period=1y&interval=1d")
    assert resp.status_code == 200
    assert len(resp.json()["candles"]) == 260


def test_get_indicators(client: TestClient) -> None:
    resp = client.get("/stocks/AAPL/indicators")
    assert resp.status_code == 200
    body = resp.json()
    assert body["ticker"] == "AAPL"
    assert body["candles_used"] == 260
    # A long rising series produces a populated indicator set + uptrend signal.
    assert body["indicators"]["sma_200"] is not None
    assert body["signals"]["trend"] == "uptrend"


def test_get_earnings(client: TestClient) -> None:
    resp = client.get("/stocks/AAPL/earnings")
    assert resp.status_code == 200
    assert resp.json()["events"][0]["hour"] == "amc"


def test_get_sectors(client: TestClient) -> None:
    resp = client.get("/market/sectors")
    assert resp.status_code == 200
    assert resp.json()["sectors"][0]["etf"] == "XLK"


def test_stock_not_found_returns_404() -> None:
    class _Failing(FakeMarketData):
        def get_snapshot(self, ticker: str) -> StockSnapshot:
            raise MarketDataError("All providers failed for quote for ZZZZ")

    app.dependency_overrides[market_data_service] = lambda: _Failing()
    try:
        resp = TestClient(app).get("/stocks/ZZZZ")
        assert resp.status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_earnings_without_finnhub_returns_503() -> None:
    class _NoFinnhub(FakeMarketData):
        def get_earnings(self, ticker: str) -> EarningsResponse:
            raise MarketDataError(
                "Earnings data requires a Finnhub API key (FINNHUB_API_KEY)."
            )

    app.dependency_overrides[market_data_service] = lambda: _NoFinnhub()
    try:
        resp = TestClient(app).get("/stocks/AAPL/earnings")
        assert resp.status_code == 503
    finally:
        app.dependency_overrides.clear()

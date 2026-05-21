"""Shared FastAPI dependencies.

Centralising the service accessors here keeps route modules thin and makes the
service layer trivial to override in tests via ``app.dependency_overrides``.
"""

from __future__ import annotations

from backend.services.market_data import MarketDataService, get_market_data_service


def market_data_service() -> MarketDataService:
    """FastAPI dependency yielding the shared :class:`MarketDataService`."""
    return get_market_data_service()

"""``/market`` routes — market-wide overviews."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.api.dependencies import market_data_service
from backend.models.schemas import SectorOverview
from backend.services.market_data import MarketDataError, MarketDataService

router = APIRouter(prefix="/market", tags=["market"])


@router.get(
    "/sectors",
    response_model=SectorOverview,
    summary="Sector performance snapshot",
)
def get_sectors(
    period: str = Query("1mo", description="Performance window, e.g. 1mo, 3mo, 1y"),
    service: MarketDataService = Depends(market_data_service),
) -> SectorOverview:
    """Return performance for the 11 SPDR sector ETFs, sorted best-first."""
    try:
        return service.get_sector_performance(period=period)
    except MarketDataError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

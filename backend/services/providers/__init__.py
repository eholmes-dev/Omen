"""Market data providers.

Each provider normalises a vendor API into the shared pydantic models. A
provider only implements the calls it can serve; unsupported calls raise
:class:`ProviderUnsupported` so :class:`~backend.services.market_data.MarketDataService`
can fall back to the next provider.
"""

from backend.services.providers.base import (
    MarketDataProvider,
    ProviderError,
    ProviderUnsupported,
)

__all__ = ["MarketDataProvider", "ProviderError", "ProviderUnsupported"]

"""Storage abstraction.

Phase 1 runs against the local filesystem (:class:`~backend.storage.local.LocalParquetStore`).
The interface is deliberately small and cloud-agnostic so an Azure Blob backed
implementation can be dropped in later without touching callers.

Keys are POSIX-style relative paths, e.g. ``"quotes/2026-05-21/AAPL.parquet"``.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

import pandas as pd


class StorageBackend(ABC):
    """Minimal key/value-ish store for DataFrames and JSON documents."""

    @abstractmethod
    def write_parquet(self, key: str, df: pd.DataFrame) -> None:
        """Persist ``df`` as Parquet under ``key``."""

    @abstractmethod
    def read_parquet(self, key: str) -> pd.DataFrame:
        """Load the Parquet object stored at ``key``."""

    @abstractmethod
    def write_json(self, key: str, obj: Any) -> None:
        """Persist ``obj`` as JSON under ``key``."""

    @abstractmethod
    def read_json(self, key: str) -> Any:
        """Load the JSON object stored at ``key``."""

    @abstractmethod
    def exists(self, key: str) -> bool:
        """Return whether an object exists at ``key``."""

    @abstractmethod
    def list(self, prefix: str = "") -> list[str]:
        """List object keys beginning with ``prefix``."""

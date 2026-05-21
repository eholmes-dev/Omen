"""Storage package — backend selection factory."""

from __future__ import annotations

from functools import lru_cache

from backend.storage.base import StorageBackend
from backend.utils.config import get_settings


@lru_cache(maxsize=1)
def get_storage() -> StorageBackend:
    """Return the configured storage backend (``STORAGE_BACKEND``)."""
    settings = get_settings()
    backend = settings.storage_backend.lower()

    if backend == "local":
        from backend.storage.local import LocalParquetStore

        return LocalParquetStore(settings.data_dir)

    if backend == "azure":
        from backend.storage.azure_blob import AzureBlobStore

        return AzureBlobStore()

    raise ValueError(
        f"Unknown STORAGE_BACKEND {settings.storage_backend!r}; expected 'local' or 'azure'."
    )


__all__ = ["StorageBackend", "get_storage"]

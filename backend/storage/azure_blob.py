"""Azure Blob Storage backend — stub for a later phase.

When implemented, this class will mirror :class:`LocalParquetStore` but back
each operation with the Azure Blob SDK (``azure-storage-blob``):

* one container per environment;
* ``key`` maps directly to the blob name;
* ``write_parquet`` / ``read_parquet`` serialise via an in-memory buffer
  (``pyarrow``) and call ``upload_blob`` / ``download_blob``;
* ``list`` uses ``list_blobs(name_starts_with=prefix)``.

It is intentionally not implemented yet: Phase 1 runs entirely on the local
filesystem (see the plan's "local-first, Azure-ready" decision). Selecting this
backend via ``STORAGE_BACKEND=azure`` raises a clear error until then.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from backend.storage.base import StorageBackend

_NOT_IMPLEMENTED = (
    "AzureBlobStore is not implemented yet. Phase 1 is local-first; "
    "set STORAGE_BACKEND=local. Azure Blob support is planned for the "
    "deployment phase."
)


class AzureBlobStore(StorageBackend):
    """Placeholder Azure Blob backend; every method raises until implemented."""

    def __init__(self, *_args: Any, **_kwargs: Any) -> None:
        raise NotImplementedError(_NOT_IMPLEMENTED)

    def write_parquet(self, key: str, df: pd.DataFrame) -> None:  # pragma: no cover
        raise NotImplementedError(_NOT_IMPLEMENTED)

    def read_parquet(self, key: str) -> pd.DataFrame:  # pragma: no cover
        raise NotImplementedError(_NOT_IMPLEMENTED)

    def write_json(self, key: str, obj: Any) -> None:  # pragma: no cover
        raise NotImplementedError(_NOT_IMPLEMENTED)

    def read_json(self, key: str) -> Any:  # pragma: no cover
        raise NotImplementedError(_NOT_IMPLEMENTED)

    def exists(self, key: str) -> bool:  # pragma: no cover
        raise NotImplementedError(_NOT_IMPLEMENTED)

    def list(self, prefix: str = "") -> list[str]:  # pragma: no cover
        raise NotImplementedError(_NOT_IMPLEMENTED)

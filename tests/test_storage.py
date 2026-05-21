"""Tests for the local Parquet storage backend."""

from __future__ import annotations

import pandas as pd
import pytest

from backend.storage.local import LocalParquetStore


def test_parquet_round_trip(tmp_path) -> None:
    store = LocalParquetStore(tmp_path)
    df = pd.DataFrame({"ticker": ["AAPL", "MSFT"], "price": [190.0, 410.0]})

    store.write_parquet("quotes/2026-05-21/snapshot.parquet", df)

    assert store.exists("quotes/2026-05-21/snapshot.parquet")
    loaded = store.read_parquet("quotes/2026-05-21/snapshot.parquet")
    pd.testing.assert_frame_equal(loaded, df)


def test_json_round_trip(tmp_path) -> None:
    store = LocalParquetStore(tmp_path)
    store.write_json("meta/run.json", {"count": 7})
    assert store.read_json("meta/run.json") == {"count": 7}


def test_list_returns_namespaced_keys(tmp_path) -> None:
    store = LocalParquetStore(tmp_path)
    store.write_json("quotes/a.json", {})
    store.write_json("indicators/b.json", {})
    assert store.list("quotes/") == ["quotes/a.json"]
    assert set(store.list()) == {"quotes/a.json", "indicators/b.json"}


def test_keys_cannot_escape_the_data_directory(tmp_path) -> None:
    store = LocalParquetStore(tmp_path)
    with pytest.raises(ValueError):
        store.write_json("../escape.json", {})

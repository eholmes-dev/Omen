"""A tiny in-memory TTL cache.

Provider calls hit rate-limited free-tier APIs, so results are cached for a
short window (``CACHE_TTL_SECONDS``). This is intentionally process-local and
simple — a distributed cache is a later-phase concern.
"""

from __future__ import annotations

import functools
import threading
import time
from collections.abc import Callable
from typing import Any, TypeVar

from backend.utils.config import get_settings

T = TypeVar("T")

_lock = threading.Lock()
_store: dict[str, tuple[float, Any]] = {}


def _make_key(prefix: str, args: tuple, kwargs: dict) -> str:
    return f"{prefix}:{args!r}:{sorted(kwargs.items())!r}"


def ttl_cache(prefix: str, ttl_seconds: int | None = None) -> Callable[[Callable[..., T]], Callable[..., T]]:
    """Decorator caching a function's return value for ``ttl_seconds``.

    ``ttl_seconds`` defaults to the configured ``CACHE_TTL_SECONDS``. All
    arguments must be hashable-reprable; that holds for the simple ticker /
    string args used by the providers.
    """

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> T:
            ttl = ttl_seconds if ttl_seconds is not None else get_settings().cache_ttl_seconds
            key = _make_key(f"{prefix}.{func.__qualname__}", args, kwargs)
            now = time.monotonic()
            with _lock:
                hit = _store.get(key)
                if hit is not None and now - hit[0] < ttl:
                    return hit[1]
            result = func(*args, **kwargs)
            with _lock:
                _store[key] = (now, result)
            return result

        return wrapper

    return decorator


def clear_cache() -> None:
    """Drop all cached entries (used by tests)."""
    with _lock:
        _store.clear()

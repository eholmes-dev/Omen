# Phase 1 Architecture — Core Data Pipeline

This document describes what is **implemented today**. The broader multi-phase
vision lives in [PROJECT_SPEC.md](PROJECT_SPEC.md).

## Goal

A locally-runnable backend that pulls stock data, computes technical indicators,
stores snapshots cheaply, and exposes everything over an HTTP API — built so the
storage and scheduling layers can move to Azure later without rewrites.

## Data flow

```
        Market APIs
   yfinance / Finnhub / Alpha Vantage
                │
                ▼
       MarketDataService          ◄── TTL cache (utils/cache.py)
   ordered provider fallback
                │
        ┌───────┴────────┐
        ▼                ▼
  Indicator engine   Scheduled jobs
  (analysis/)        (jobs/) ──► Storage (Parquet)
        │                          │
        ▼                          ▼
     FastAPI  ◄────────────  StorageBackend
   (api/ routes)            local now / Azure Blob later
```

## Components

| Layer        | Module                       | Responsibility |
|--------------|------------------------------|----------------|
| Config       | `backend/utils/config.py`    | Env-driven `Settings` (pydantic-settings). |
| Caching      | `backend/utils/cache.py`     | In-memory TTL cache for provider calls. |
| Providers    | `backend/services/providers/`| Vendor adapters → shared pydantic models. |
| Orchestration| `backend/services/market_data.py` | Ordered fallback across providers. |
| Indicators   | `backend/analysis/indicators.py`  | RSI/MACD/SMA/EMA/Bollinger + signal flags. |
| Models       | `backend/models/schemas.py`  | Pydantic contract types. |
| Storage      | `backend/storage/`           | `StorageBackend` ABC; local Parquet impl. |
| Jobs         | `backend/jobs/`              | Refresh jobs + local APScheduler. |
| API          | `backend/api/`               | FastAPI app and routes. |

## Provider roles

| Provider       | Used for                        | API key |
|----------------|---------------------------------|---------|
| yfinance       | Candles (primary), profile      | none    |
| Finnhub        | Quotes, profile, earnings       | required |
| Alpha Vantage  | Daily-candle fallback only      | required |

`MarketDataService` tries providers in a fixed preference order per call type
and raises `MarketDataError` only when all available providers fail.

## Key design decisions

- **Local-first, Azure-ready.** `StorageBackend` and the scheduler are
  abstractions; `AzureBlobStore` and Azure Timer triggers slot in later.
- **Deterministic core.** The indicator engine is pure and predictive-free —
  it describes the data, it does not forecast prices.
- **Blocking SDKs, threadpooled.** Provider SDKs are synchronous; API handlers
  are plain `def` so FastAPI runs them in its threadpool.
- **Cost control.** A short TTL cache fronts provider calls to stay within
  free-tier limits and the project's monthly cost target.

## Not yet implemented

News/sentiment (Phase 2), Claude analysis (Phase 3), opportunity scoring &
`/stocks/trending` (Phase 4), the Next.js frontend, live Azure deployment, and
PostgreSQL. See `PROJECT_SPEC.md`.

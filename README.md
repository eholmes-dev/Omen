# Omen — AI Market Trend Analyzer

An AI-powered market intelligence platform that functions as an **AI financial research
assistant**, not a stock predictor. It combines deterministic market analytics, news/sentiment
(later phases), and AI summarization to surface trending stocks, opportunities, and risks.

> **Informational only — not financial advice.** Analysis is generated for research purposes
> and provides confidence ranges, not guarantees.

## Status: Phase 1 — Core Data Pipeline

This repo currently contains the scaffold plus Phase 1: a locally-runnable backend that pulls
stock data, computes technical indicators, stores snapshots, and exposes them over an HTTP API.
See [docs/PROJECT_SPEC.md](docs/PROJECT_SPEC.md) for the full multi-phase roadmap and
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the Phase 1 design.

## Setup

```bash
python -m venv .venv
# Windows:  .venv\Scripts\activate
# Unix:     source .venv/bin/activate

pip install -r requirements-dev.txt

cp .env.example .env   # then fill in FINNHUB_API_KEY / ALPHAVANTAGE_API_KEY
```

`yfinance` (the primary candle source) needs no API key, so the API works without keys —
the keys enrich quotes and earnings data.

## Run

```bash
uvicorn backend.api.main:app --reload
```

Open <http://localhost:8000/docs> for the interactive API.

### Endpoints

| Method | Path                          | Description                          |
|--------|-------------------------------|--------------------------------------|
| GET    | `/health`                     | Liveness check                       |
| GET    | `/stocks/{ticker}`            | Latest quote + company profile       |
| GET    | `/stocks/{ticker}/history`    | OHLCV candles (`?period=&interval=`) |
| GET    | `/stocks/{ticker}/indicators` | Technical indicators + signal flags  |
| GET    | `/stocks/{ticker}/earnings`   | Upcoming/recent earnings events      |
| GET    | `/market/sectors`             | Sector performance snapshot          |

## Scheduled jobs

Run a refresh job manually (writes Parquet snapshots under `./data/`):

```bash
python -m backend.jobs.refresh_quotes
python -m backend.jobs.refresh_indicators
```

Run the local scheduler (APScheduler) which executes jobs on the Phase 1 cadence:

```bash
python -m backend.jobs.scheduler
```

## Tests

```bash
pytest
```

External APIs are mocked, so the suite runs fully offline.

## Project layout

```
backend/
  api/        FastAPI app + routes
  services/   market data providers + orchestration
  analysis/   technical indicator engine
  models/     pydantic schemas
  storage/    storage abstraction (local Parquet now, Azure Blob later)
  jobs/       scheduled refresh jobs + local scheduler
  utils/      config, logging, caching
infrastructure/ Azure-deployment notes (no code yet)
docs/           project spec + architecture
tests/          unit + API smoke tests
```

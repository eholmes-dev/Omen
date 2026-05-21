# AI Market Trend Analyzer — Project Specification

> Preserved verbatim from the original design document. This is the full
> multi-phase roadmap; the repository currently implements **Phase 1** only.

## Project Goal

Build an AI-powered market intelligence platform that:

- Pulls real-time and historical stock market data
- Aggregates reputable financial news and earnings information
- Analyzes technical indicators + sentiment
- Uses Claude AI to summarize opportunities and risks
- Produces short-term and long-term investment insights
- Stores data cheaply and scales efficiently on Azure
- Prioritizes free/low-cost APIs and infrastructure

## Core Product Vision

The platform should function more like an **"AI financial research assistant"**
instead of **"AI predicts stocks."**

The system combines deterministic market indicators, news aggregation, sentiment
analysis, AI-generated summaries, and ranking/scoring systems to surface:
trending stocks, earnings opportunities, momentum plays, long-term growth
candidates, and unusual market activity.

## Tech Stack

- **Backend:** Python 3.12+, FastAPI, Azure Functions, AsyncIO
- **AI:** Claude API; optional future local models for embeddings/classification
- **Frontend:** Next.js, Tailwind, shadcn/ui, Recharts
- **Storage:** Azure Blob Storage, PostgreSQL (later stage), Parquet files for analytics/history
- **Market data:** yfinance, Finnhub, Alpha Vantage
- **News sources:** Reuters RSS, CNBC RSS, Yahoo Finance, SEC filings, MarketWatch
- **Infrastructure:** Azure Functions, Azure Storage, Azure Static Web Apps or Vercel

## MVP Phases

- **Phase 1 — Core Data Pipeline:** stock data, technical indicators, storage.
- **Phase 2 — News + Sentiment:** RSS aggregation, article extraction, sentiment scoring.
- **Phase 3 — Claude Intelligence Layer:** human-readable investment analysis.
- **Phase 4 — Opportunity Scoring Engine:** weighted ranking of opportunities.

### Opportunity scoring weights

| Category            | Weight |
|---------------------|--------|
| Technical Momentum  | 25%    |
| Earnings Strength   | 20%    |
| News Sentiment      | 20%    |
| Relative Volume     | 10%    |
| Sector Strength     | 10%    |
| Analyst Upgrades    | 5%     |
| Volatility Risk     | 10%    |

## API Design (target)

- Stocks: `GET /stocks/{ticker}`, `/stocks/{ticker}/analysis`, `/stocks/trending`
- Opportunities: `GET /opportunities/short-term`, `/opportunities/long-term`
- News: `GET /news/latest`, `/news/{ticker}`
- Market: `GET /market/summary`, `/market/sectors`

## Scheduling (target)

| Job                | Frequency |
|--------------------|-----------|
| Market Quotes      | 5 min     |
| News Pull          | 10 min    |
| Indicator Updates  | 15 min    |
| Earnings Scan      | Hourly    |
| Claude Analysis    | Hourly    |
| Daily Summary      | Daily     |

## Initial MVP Scope

**Do build:** hourly analysis, top opportunity rankings, earnings summaries,
news sentiment, dashboard, watchlists.

**Do not build yet:** automated trading, brokerage integrations, ultra-low
latency streaming, options strategies, HFT systems.

## Performance + Cost Goals

Keep monthly cost under **$25–75/month** initially via aggressive caching,
batched API requests, Parquet historical storage, avoiding unnecessary Claude
calls, and precomputed rankings.

## Important Engineering Principle

The AI should **explain signals, summarize data, and reduce information
overload**. The AI should **not hallucinate price targets, invent metrics, or
directly predict stock prices**. Deterministic analytics always drive the system.

## AI Safety + Compliance

The application should avoid direct financial guarantees and "guaranteed
returns", clearly state that analysis is informational, and provide confidence
ranges instead of certainty. Standing disclaimer: **"Not financial advice."**

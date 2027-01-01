<p align="center">
  <img src="docs/images/logo.png?raw=true" alt="dealgraph Logo" width="130" style="border-radius: 24px;" />
</p>

<h1 align="center">dealgraph</h1>

<p align="center">
  <a href="https://dealgraph-mu.vercel.app"><img src="https://img.shields.io/badge/Live%20Demo-dealgraph--mu.vercel.app-0B1628?style=flat-square" alt="Live Demo" /></a>
  <img src="https://img.shields.io/badge/Python-3.12%2B-3776AB?style=flat-square" alt="Python 3.12+" />
  <img src="https://img.shields.io/badge/Next.js-15-000000?style=flat-square" alt="Next.js 15" />
  <img src="https://img.shields.io/badge/LangGraph-HITL%20Gate-047857?style=flat-square" alt="LangGraph HITL Gate" />
  <img src="https://img.shields.io/badge/License-MIT-B45309?style=flat-square" alt="MIT License" />
</p>

B2B deal-desk copilot and Give-Get negotiation matrix powered by Python 3.12, FastAPI, LangGraph, PostgreSQL (with SQLite WAL fallback), and Next.js.

`dealgraph` parses buyer pushback emails requesting discounts, Net-90 payment terms, scope additions, or custom SLAs. It computes exact integer-cent gross margin and working-capital financing costs, builds three reciprocal Give-Get counter-offers, pauses at a human-in-the-loop (HITL) VP approval gate when a deal breaches policy floors, and drafts both a diplomatic reply email and a printable A4 approval memo.

<p align="center">
  <img src="docs/images/dealgraph_demo.gif" alt="dealgraph end-to-end demo" width="900" />
</p>

## Live Screenshots

| Margin Waterfall & Give-Get Matrix | Approved Reply & A4 Memo |
| --- | --- |
| ![Margin Waterfall and Give-Get Matrix](docs/images/dealgraph_waterfall_gate.png) | ![Approved Diplomatic Reply](docs/images/dealgraph_approved_reply.png) |

| Playbook Policy Floors & Rules | Approved Deals Ledger |
| --- | --- |
| ![Playbook Policy Rules](docs/images/dealgraph_rules_desktop.png) | ![Approved Deals Ledger](docs/images/dealgraph_ledger_desktop.png) |

## Key Features

- **Pushback Email Parser**: Extracts discount percentages, payment term requests (`Net-XX` or upfront), contract length (`12/24/36` months), scope additions, custom SLA requests, and case-study/logo signals.
- **Exact Integer-Cent Economics**: Zero floating-point drift. Computes baseline profit, discounted revenue, working-capital financing cost above baseline payment terms, effective margin in basis points, profit erosion percentage, and break-even deal volume multiplier.
- **Reciprocal Give-Get Matrix**: Generates three structured counter-offers (`Margin-Protective`, `Balanced Give-Get`, and `Scope-Adjusted`), each with exact recomputed margin and cashflow impact.
- **LangGraph HITL VP Approval Gate**: Uses `StateGraph` with `interrupt()` to halt deals breaching margin floor, auto-approve discount limits, max payment days, or custom scope/SLA rules until a reviewer selects a counter-offer, approves an exception, or rejects.
- **Diplomatic Reply and A4 Deal Memo**: Produces a plain-text, copy-ready response email aligned with the approved option plus a print-styled A4 Deal Approval Memo and formula-safe CSV ledger export.
- **Zero-Key Deterministic Mode**: Works completely offline with no LLM API key required. Optional OpenAI or Anthropic credentials refine reply tone without touching calculated figures.
- **Dual Persistence**: Uses Supabase Postgres (`dealgraph_*` tables with workspace-scoped RLS and `SECURITY INVOKER` rate-limit RPC) when configured, and falls back to SQLite WAL locally.

## Ecosystem Positioning

`dealgraph` focuses exclusively on live B2B concession negotiation and commercial approval governance:

| Companion Project | Responsibility | Boundary vs `dealgraph` |
| --- | --- | --- |
| [brief2scope](https://github.com/alexandrmotologa/brief2scope) | Pre-project scoping cockpit turning client briefs into WBS hours and A4 SOWs | Estimates initial project effort and SOWs rather than post-proposal discount and Net-XX negotiation |
| [offerbench](https://github.com/alexandrmotologa/offerbench) | HR compensation band governance and gross-to-net candidate offer simulator | Compares employment packages rather than B2B commercial deal margins |
| [disputeguard](https://github.com/alexandrmotologa/disputeguard) | Chargeback compelling-evidence compiler and bank rebuttal generator | Handles post-payment card disputes rather than pre-close deal approvals |
| [sop2flow](https://github.com/alexandrmotologa/sop2flow) | Compiles natural-language SOPs into n8n JSON and typed workflows | General SOP compiler rather than an interactive negotiation and margin gate |

## Architecture Overview

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/MARGIN_AND_GIVE_GET_MATH.md](docs/MARGIN_AND_GIVE_GET_MATH.md).

## Quick Start

### Prerequisites

- Python 3.12+
- Node.js 20+ and npm

### 1. Environment Configuration

```bash
cp .env.example .env
```

Leave `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `OPENAI_API_KEY`, and `ANTHROPIC_API_KEY` empty to run in deterministic offline mode with SQLite WAL storage.

### 2. Backend Setup (FastAPI + LangGraph)

```bash
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt pytest ruff
uvicorn api.index:app --reload --port 8000
```

### 3. Frontend Setup (Next.js)

In a separate terminal:

```bash
npm install
npm run dev
```

Open `http://localhost:3000`. The dev server proxies `/api/*` requests to `http://127.0.0.1:8000/api/*`.

## Verification Commands

```bash
# Backend lint and tests
ruff check dealgraph api tests
pytest -q

# Frontend checks
npm run typecheck
npm run lint
npm run build
```

## API Summary

- `GET /api/health` - Liveness and storage backend status
- `GET /api/scenarios` - Three realistic EU/US buyer pushback scenarios
- `GET /api/rules` / `PUT /api/rules` - Read or update workspace policy floors and Give-Get rules
- `POST /api/deals/evaluate` - Synchronous LangGraph evaluation
- `POST /api/deals/evaluate/stream` - Server-Sent Events streaming evaluation
- `POST /api/deals/{deal_id}/decision` - Resume paused HITL VP approval gate (`counter_offer`, `approve_exception`, or `reject`)
- `GET /api/deals` - Paginated ledger of deals (`limit`, `offset`, `status`)
- `GET /api/deals/{deal_id}` - Fetch single deal record
- `DELETE /api/deals/{deal_id}` - Delete a deal record
- `GET /api/deals/export.csv` - Formula-safe CSV export
- `GET /api/deals/{deal_id}/memo` - Structured Markdown A4 deal memo

## Deployment on Vercel

This repository deploys as a hybrid Next.js + Python FastAPI app via `vercel.json`.

Optional Vercel environment variables:
- `SUPABASE_URL`
- `SUPABASE_ANON_KEY` (mark as sensitive)
- `OPENAI_API_KEY` or `ANTHROPIC_API_KEY` (optional, mark as sensitive)

Apply [docs/supabase_schema.sql](docs/supabase_schema.sql) to your Supabase Postgres database before enabling Postgres persistence.

## Documentation

Full documentation index is in [docs/INDEX.md](docs/INDEX.md).

## License

MIT. See [LICENSE](LICENSE).

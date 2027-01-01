# Architecture

`dealgraph` is a hybrid Next.js + Python FastAPI application structured around a deterministic LangGraph negotiation pipeline. Every stage runs cleanly with zero external LLM keys; optional OpenAI or Anthropic credentials can refine email phrasing without altering numeric terms.

## Request Flow

1. Next.js (`src/app/`) serves three routes:
   - `/` Deal-Desk Graph, Margin Waterfall, Give-Get Counter-Offer Matrix, VP Approval Gate, and Diplomatic Reply Composer.
   - `/rules` Workspace Playbook Policy Floors and reciprocal Give-Get rule configuration.
   - `/ledger` Historical deal audit log, profit-preserved summary, formula-safe CSV export, and printable A4 Deal Approval Memo.
2. Client calls hit `/api/*`. On Vercel, `vercel.json` routes `/api/*` directly to the FastAPI ASGI entrypoint (`api/index.py`). During local development, `next.config.ts` rewrites `/api/*` to `http://127.0.0.1:8000/api/*`.
3. Evaluation runs through a LangGraph `StateGraph` (`dealgraph/graph.py`):
   - `parse_asks`: extracts discount percentages, payment term requests (`Net-XX` or upfront), term length (`12/24/36` months), scope additions, SLA commitments, and case-study/logo signals from the buyer message.
   - `compute_economics`: computes exact integer-cent baseline profit, discounted revenue, working-capital financing cost above the baseline payment days, effective profit, effective margin basis points, profit erosion percentage, and break-even volume uplift.
   - `select_give_gets`: builds three structured counter-offer tiers (`Margin-Protective`, `Balanced Give-Get`, `Scope-Adjusted`) with recomputed integer-cent economics for each option.
   - `policy_floor_gate`: checks whether effective margin drops below the workspace floor margin, discount exceeds auto-approve max, payment terms exceed max auto Net days, or custom SLA / scope additions were requested. When triggered, the graph pauses via LangGraph `interrupt()` and persists the deal as `awaiting_vp_approval`.
   - `draft_reply`: generates a plain-text subject, diplomatic response email aligned with the selected counter-offer (or approval decision), and structured A4 memo summary.

## Streaming Contract

`POST /api/deals/evaluate/stream` emits Server-Sent Events (`text/event-stream`):
- `stage`: emitted as each graph node starts and completes, carrying node name, duration in milliseconds, and compact summary fields.
- `result`: emitted once when evaluation completes or pauses at the VP approval gate, containing the full deal payload.
- `error`: emitted with a safe error code and human-readable message if validation or execution fails.

`POST /api/deals/evaluate` provides the equivalent synchronous JSON response for scripts, tests, and non-streaming clients.

## Persistence Strategy

- Primary cloud mode: Supabase Postgres using `SUPABASE_ANON_KEY` (or publishable key) and strict PostgREST RLS policies keyed to the `x-dealgraph-workspace` header (`dealgraph_deals`, `dealgraph_rules`) and `x-dealgraph-bucket` header (`dealgraph_rate_limits`). All RPC functions use `SECURITY INVOKER` and an explicit `search_path`.
- Offline / local fallback: SQLite in WAL mode (`DEALGRAPH_SQLITE_PATH`, defaulting to `./dealgraph.db` locally and `/tmp/dealgraph.db` on Vercel serverless when Supabase env vars are unset). Both backends share identical Pydantic return models and workspace scoping.

## Security Boundaries

- Strict Pydantic v2 bounds on all inputs (`list_price_cents > 0`, `direct_cost_cents < list_price_cents`, `discount_bps <= 9000`, `payment_days <= 365`, `buyer_message <= 4000` chars).
- No `dangerouslySetInnerHTML`: emails, memos, and buyer notes render strictly as React text nodes.
- Formula-safe CSV export neutralizes leading `=`, `+`, `-`, `@`, tab, and carriage-return characters.
- Per-workspace/client rate limiting (`429` with `Retry-After`) backed by Postgres RPC or SQLite counter table.
- Security response headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`) and configurable CORS allowlist.
- Structured JSON logs omit raw buyer email bodies, secrets, and API keys.

# `dealgraph`: Architecture, Engineering and Vercel Deployment Master Plan

> B2B Commercial Negotiation, Margin & Cashflow Guardrail, `Give-Get` Concession Matrix, and Human-in-the-Loop VP Approval Agent built with Python 3.12, FastAPI, LangGraph, PostgreSQL, and Next.js.
> Target Positioning: Applied AI Engineer, Commercial/RevOps Automation Architect, Full-Stack Python + Next.js Developer.
> Ecosystem Synergy: Automates **live B2B deal-desk concession checks** (discounts, Net-90 payment terms, scope swaps) with exact integer-cent margin math and diplomatic reply drafting, maintaining `0%` overlap with pre-project WBS scoping, HR offer comparison, or invoice dispute tools.

---

## 1. Executive Summary and Strategic Positioning

### 1.1 Real-World Business Problem
Agencies, B2B SaaS teams, and freelance consultancies lose 10% to 25% of net profit during closing conversations because sales reps answer aggressive buyer requests reactively:
1. **Unpriced Discounts & Payment Terms:** Saying *"Sure, 20% off and Net-90 payment"* feels small until you compute exact gross margin erosion (a 20% price cut on a 40% margin deal cuts **net profit in half!**) and working-capital cashflow cost.
2. **One-Way Free Concessions:** Reps give away price reductions without demanding a reciprocal **Give-Get** trade (annual upfront billing, multi-year term, smaller scope, case study rights).
3. **Inconsistent Escalation Governance:** Deals dropping below the company margin floor close silently without Sales Lead / CFO review.

### 1.2 Ecosystem Positioning Across Related Public Repositories (`0% Overlap`)

| Companion Project | Primary Responsibility | Clear Boundary vs `dealgraph` |
| --- | --- | --- |
| [brief2scope](https://github.com/alexandrmotologa/brief2scope) | Pre-project scoping cockpit turning client PDF/DOCX briefs into WBS hours & A4 SOWs | Estimates *initial project effort & SOW*; does not handle post-proposal buyer discount/payment-term negotiation or `Give-Get` trades |
| [offerbench](https://github.com/alexandrmotologa/offerbench) | Compares candidate **HR employment compensation packages** | Recruiting/HR salary comparisons; unrelated to B2B sales margin math or commercial concession approvals |
| [disputeguard](https://github.com/alexandrmotologa/disputeguard) | Stripe/Visa CE 3.0 chargeback representment compiler | Post-payment card dispute recovery; unrelated to B2B sales deal-desk negotiation |
| [sop2flow](https://github.com/alexandrmotologa/sop2flow) | Compiles Markdown SOPs into FlowIR/n8n JSON | General SOP compiler; not an interactive deal-desk margin & negotiation agent |
| `dealgraph` (this project) | **LangGraph B2B Deal-Desk & `Give-Get` Negotiation Agent** parsing buyer pushback emails, computing exact integer-cent **Gross Margin + Working-Capital Cost**, mapping reciprocal `Give-Get` counter-offers, pausing at a **VP Sales HITL Gate** when below margin floor, and drafting ready-to-send diplomatic replies | Dedicated commercial B2B deal-desk agent |

### 1.3 Portfolio and GitHub Positioning
- **GitHub Metadata Coupling (13 Topics across 4 Dimensions):**
  - *Primary Domain*: `revops`, `deal-desk`, `b2b-sales`, `langgraph`
  - *Protocols / Formats*: `postgresql`, `json-schema`, `server-sent-events`, `markdown`
  - *Engineering Patterns*: `human-in-the-loop`, `margin-modeling`, `give-get-matrix`, `policy-gate`
  - *Stack / Category*: `python`, `fastapi`, `nextjs`
- **90-Second Demo Hook:** Paste a realistic client pushback email (*"We love the proposal for EUR 48,000, but our CFO needs a 25% discount and Net-90 payment terms to sign this week"*). Watch the **LangGraph Deal-Desk Graph** parse every ask, compute exact **`Gross Margin drops 42.0% -> 22.7%`** + **`Net-90 financing cost`**, light up **`BELOW 30% FLOOR -> VP HITL PAUSE`**, suggest 3 concrete **`Give-Get` Counter-Offers** (e.g., *`-10% discount` ONLY paired with `100% upfront annual payment`*), let the reviewer pick/approve a counter-offer, and output the crisp, diplomatic reply email + audit log.

---

## 2. System Architecture

```text
+-----------------------------------------------------------------------+
|     Next.js Executive Commercial Desk Studio (src/app/)               |
|  Buyer Email Intake -> Margin Waterfall -> Give-Get Matrix -> Reply   |
+-----------------------------------------------------------------------+
                                   |
                   REST + Server-Sent Events (/api/*)
                                   v
+-----------------------------------------------------------------------+
|        Python 3.12 FastAPI + LangGraph Deal Engine (dealgraph/)       |
|                                                                       |
|  [START] -> [parse_asks]       (extracts discount %, Net-XX days,     |
|                   |             scope additions, SLA & lock-in asks)  |
|                   v                                                   |
|           [compute_economics]  (exact Decimal / integer-cent margin,  |
|                   |             cashflow days cost, break-even % )    |
|                   v                                                   |
|          [select_give_gets]    (maps buyer asks to reciprocal trades) |
|                   |                                                   |
|                   v                                                   |
|          [policy_floor_gate]                                          |
|             |            |                                            |
|     (>= floor)       (< floor / Net > 45 / custom SLA)                |
|             |            v                                            |
|             |    [HITL interrupt() VP Approval]                       |
|             |            | (selects counter-offer / approves)         |
|             +-----+------+                                            |
|                   v                                                   |
|            [draft_reply]       (clean diplomatic email + A4 memo)     |
+-----------------------------------------------------------------------+
                                   |
                                   v
+-----------------------------------------------------------------------+
|   Supabase Postgres (dealgraph_* deals, playbooks & approval ledger)  |
|   + SQLite WAL local fallback when offline                            |
+-----------------------------------------------------------------------+
```

---

## 3. Exact Financial Math & Policy Gate Specifications

### 3.1 Integer-Cent Margin & Working-Capital Cost (Zero Float Drift)
Given base deal values (`list_price_cents`, `direct_cost_cents`, `annual_cost_of_capital_bps`, e.g., `800 bps = 8.0%/yr`):
1. **Baseline Gross Margin %:**
   `base_margin = (list_price_cents - direct_cost_cents) / list_price_cents`
2. **Discounted Revenue (`discount_bps`):**
   `net_price_cents = list_price_cents * (10000 - discount_bps) // 10000`
3. **Working-Capital Financing Cost (`payment_terms_days` vs `baseline_days = 15`):**
   `extra_days = max(0, payment_terms_days - baseline_days)`
   `financing_cost_cents = round(net_price_cents * (annual_cost_of_capital_bps / 10000) * (extra_days / 365))`
4. **Effective Net Margin %:**
   `effective_profit_cents = net_price_cents - direct_cost_cents - financing_cost_cents`
   `effective_margin_pct = (effective_profit_cents / net_price_cents) * 100`
5. **Profit Erosion Alert:** Shows exact `%` of original profit dollars erased (`-54% profit loss` on a `-20%` discount at `40%` baseline margin!).

### 3.2 Reciprocal `Give-Get` Playbook Matrix
Never gives free discounts. Each requested concession maps deterministically to 3 structured counter-offer tiers:
- **Option A (`Margin-Protective / Recommended`):** Hold list price or max `-5%`, offer phased milestones instead of Net-90.
- **Option B (`Balanced Give-Get`):** Offer `-10%` strictly conditional on `100% upfront payment` OR `24-month commitment` + `logo/case-study right`.
- **Option C (`Scope-Adjusted`):** Match buyer's budget cap by removing Phase-2 modules cleanly rather than discounting hourly/unit rates.

### 3.3 Storage Schema (`dealgraph_*` & SQLite Fallback)
- `dealgraph_deals` (`deal_id`, `workspace_id`, `client_name`, `currency`, `list_price_cents`, `direct_cost_cents`, `floor_margin_pct`, `buyer_message`, `parsed_asks jsonb`, `economics_json jsonb`, `counter_offers jsonb`, `status`, `selected_option`, `approver_name`, `approval_note`, `draft_reply`, `created_at`)
- `dealgraph_rules` (`workspace_id`, `floor_margin_pct`, `max_discount_auto_pct`, `max_net_days_auto`, `cost_of_capital_bps`, `updated_at`)
- `dealgraph_rate_limits` + RPC `dealgraph_consume_rate_limit`

### 3.4 Edge Cases & Security Guardrails
1. **Negative Margin / >100% Discount Guard:** Inputs outside valid commercial bounds (`discount > 90%`, `list_price <= 0`, `payment_days > 365`) return structured `422` validation errors.
2. **Multi-Currency Display Consistency:** Supports `EUR`, `USD`, `GBP` cleanly using exact minor units (`cents`/`pence`) without floating-point rounding drift.
3. **Input Bounds & XSS Safety:** Buyer email capped at `4,000` chars; rendered safely as plain React text nodes (no `dangerouslySetInnerHTML`).
4. **Deterministic Parity:** Pushback parser, exact `Decimal`/integer-cent economics, `Give-Get` selection, approval gate, and clean diplomatic reply drafting run 100% deterministically with zero external LLM key; optional API key refines email tone.

---

## 4. Core Workflows and UI Routes

1. **`/` (Deal-Desk Graph, Margin Waterfall & VP Gate):**
   - Paste a buyer email + enter deal size/direct cost/currency (or load 1 of 3 realistic EU/US pushback cases: *German SaaS `-25% + Net-90`*, *Scope Creep for Same Price*, *Annual Prepay Trade*).
   - Live LangGraph pipeline bar streaming over SSE -> **Before vs After Margin Waterfall** -> **3 `Give-Get` Counter-Offer Cards** -> **HITL VP Approval Gate** (when below floor or Net > 45 days) -> **Copyable Diplomatic Reply Email**.
2. **`/rules` (Playbook Policy Floors & `Give-Get` Rules):**
   - Edit `Floor Margin %`, `Auto-Approve Max Discount %`, `Max Net Days`, and `Annual Cost of Capital %`, plus customize reciprocal `Give-Get` trade rules per workspace.
3. **`/ledger` (Approved Deals Log & A4 Deal Memo):**
   - Review historical deals (`Auto-Approved`, `VP Counter-Offered`, `Rejected`), inspect profit preserved (`+EUR X` saved vs granting raw buyer ask), export CSV (formula-safe) or print A4 Deal Approval Memo.

---

## 5. UX, Visual Design Identity and Technical Stack

### 5.1 Distinct Visual Identity (Executive Navy & Warm Ivory Commercial Desk)
- **Genre & Palette:** *Private-Banking Commercial Desk* combining Deep Midnight Navy Header (`#0B1628`) over Crisp Ivory Surface (`#F8F7F4`), Pure White Cards (`#FFFFFF`), Fine Rule (`#E2DFD7`), Navy Primary Ink (`#0F172A`), Muted Slate (`#475569`), Margin Safe Emerald (`#047857`), Trade Gold/Amber (`#B45309`), Floor Breach Burgundy (`#9F1239`).
- **Typography:** `Fraunces` (or `Lora`) for deal titles and executive reply headers, `Inter` for clean commercial cards and controls, `JetBrains Mono` (`tabular-nums`) for exact currency cents, margins `%`, Net-XX days, and profit-erosion deltas.
- **Anti-Slop Floor:** Zero neon gradients, zero decorative pills, `white-space: nowrap; flex-shrink: 0` on all buttons/tabs/badges, WCAG 2.1 AA contrast, `@media print` A4 Deal Memo stylesheet.
- **Distinct Home (`/`) Layout:** **Margin Erosion Waterfall + 3-Column `Give-Get` Counter-Offer Matrix** leading straight into the diplomatic reply composer.

### 5.2 Stack & Vercel Deployment
- **Frontend:** Next.js 15+ (App Router), React 19, TypeScript, Tailwind CSS (`src/`).
- **Backend:** Python 3.12 FastAPI + LangGraph + Pydantic v2 + exact integer-cent math + Supabase Postgres + SQLite WAL fallback (`dealgraph/`, `api/index.py`).
- **Vercel Hybrid Routing:** `vercel.json` + `next.config.ts` dev rewrite.

---

## 6. Directory Structure

```text
dealgraph/
├── api/
│   └── index.py                             # Vercel Python FastAPI ASGI entrypoint
├── dealgraph/
│   ├── __init__.py
│   ├── config.py                            # Default floor rules, currencies, bounds
│   ├── parser.py                            # Buyer pushback parser (discount %, Net-XX, scope, SLA)
│   ├── economics.py                         # Exact integer-cent margin & Net-XX working-capital math
│   ├── playbook.py                          # Reciprocal Give-Get 3-option counter-offer generator
│   ├── reply.py                             # Diplomatic negotiation email composer (+ optional LLM)
│   ├── graph.py                             # LangGraph StateGraph + interrupt() VP approval gate
│   ├── exporters.py                         # Formula-safe CSV & Markdown deal memo export
│   ├── storage.py                           # Supabase Postgres + SQLite WAL persistence
│   ├── seed.py                              # 3 realistic B2B pushback email scenarios
│   └── server.py                            # FastAPI REST + SSE routes
├── src/
│   ├── app/                                 # /, /rules, /ledger + globals.css + layout.tsx
│   ├── components/                          # MarginWaterfall, GiveGetCards, VpGateModal, ReplyComposer, NavBar
│   └── lib/                                 # Typed API + SSE client, currency/CSV helpers
├── docs/
│   ├── ARCHITECTURE.md
│   ├── MARGIN_AND_GIVE_GET_MATH.md
│   ├── supabase_schema.sql
│   └── images/
├── tests/                                   # pytest suite (margin math, Net-90 cost, parser, gate, API)
├── pyproject.toml
├── requirements.txt
├── package.json
├── next.config.ts
├── vercel.json
├── .env.example
├── LICENSE
├── README.md
└── MASTER_PLAN.md
```

---

## 7. Implementation and Verification Roadmap

1. **Phase 1: Ecosystem Audit, Docs & Public GitHub Repo**
   - Document `0%` overlap, create public GitHub repo (`About` + 12-14 topics), add `LICENSE`, `.env.example`, `docs/`, and initial `README.md`.
2. **Phase 2: Supabase Schema & SQLite WAL Parity**
   - Author `docs/supabase_schema.sql` (`dealgraph_*` tables, RLS, rate-limit RPC) + SQLite parity.
3. **Phase 3: Python Deal-Desk Engine (`dealgraph/`, `api/`, `tests/`)**
   - Implement pushback parser, integer-cent margin/cashflow calculator, `Give-Get` generator, diplomatic reply composer, LangGraph `interrupt()` VP gate, and full `pytest` + `ruff` suite.
4. **Phase 4: Next.js Executive Commercial UI (`src/`)**
   - Build `/`, `/rules`, `/ledger` with Margin Waterfall, 3-option `Give-Get` cards, VP approval flow, reply composer, and A4 Deal Memo print/CSV export.
5. **Phase 5: Automated QA, Vercel Live Deployment & Responsive/A11y Audit**
   - Verify `pytest`, `ruff`, `tsc --noEmit`, `eslint .`, `next build`, deploy to Vercel, test live email pushback -> VP gate -> reply flow, and run 6-viewport Playwright + accessibility checks.
6. **Phase 6 (Deferred to Final Stage): Branding, Screenshots & Demo GIF**
   - Logo, live screenshots, and `docs/images/dealgraph_demo.gif` deferred until the final stage.

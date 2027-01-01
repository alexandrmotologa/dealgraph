# Margin Math and Give-Get Matrix Specification

All monetary calculations in `dealgraph/economics.py` use Python integers (minor currency units: cents or pence) and basis points (`1% = 100 bps`). Intermediate ratios use `decimal.Decimal` with `ROUND_HALF_UP`. Floating-point arithmetic is never used for money or policy threshold comparisons.

## Inputs

- `list_price_cents`: integer `> 0`
- `direct_cost_cents`: integer `>= 0` and `< list_price_cents`
- `discount_bps`: integer in `0..9000` (`0%` to `90%`)
- `payment_terms_days`: integer in `0..365`
- `baseline_net_days`: integer in `0..90` (default `15`)
- `annual_cost_of_capital_bps`: integer in `0..3000` (default `800`, i.e. `8.00%`)
- `floor_margin_bps`: integer in `0..9500` (default `3000`, i.e. `30.00%`)
- `scope_addon_cost_cents`: integer `>= 0` (estimated delivery cost of unpriced buyer scope additions)

## Exact Formulas

1. **Baseline Gross Profit and Margin**
   - `baseline_profit_cents = list_price_cents - direct_cost_cents`
   - `baseline_margin_bps = round_half_up(baseline_profit_cents * 10000 / list_price_cents)`

2. **Discounted Net Price**
   - `discount_amount_cents = round_half_up(list_price_cents * discount_bps / 10000)`
   - `net_price_cents = list_price_cents - discount_amount_cents`

3. **Working-Capital Financing Cost**
   - `extra_days = max(0, payment_terms_days - baseline_net_days)`
   - `financing_cost_cents = round_half_up(net_price_cents * annual_cost_of_capital_bps * extra_days / (10000 * 365))`

4. **Total Effective Cost and Profit**
   - `total_cost_cents = direct_cost_cents + scope_addon_cost_cents + financing_cost_cents`
   - `effective_profit_cents = net_price_cents - total_cost_cents`
   - `effective_margin_bps = round_half_up(effective_profit_cents * 10000 / net_price_cents)`

5. **Profit Erosion vs Baseline**
   - `profit_delta_cents = effective_profit_cents - baseline_profit_cents`
   - `profit_erosion_bps = round_half_up((baseline_profit_cents - effective_profit_cents) * 10000 / baseline_profit_cents)`
   - Positive `profit_erosion_bps` indicates share of original gross profit erased by the concession bundle.

6. **Early-Payment Credit (for Upfront Counter-Offers)**
   - When a counter-offer improves terms below `baseline_net_days`, financing cost is `0`. Any saved working capital vs the buyer's requested `payment_terms_days` is reported separately as `cashflow_saved_cents`.

7. **Break-Even Volume Multiplier**
   - If `effective_profit_cents > 0`, `break_even_deals_bps = round_half_up(baseline_profit_cents * 10000 / effective_profit_cents)` (e.g., `20000 bps` means `2.00x` deal volume is required to earn the same profit dollars).

## Policy Gate Triggers

A deal pauses at `awaiting_vp_approval` (LangGraph `interrupt()`) when any of the following holds:
- `effective_margin_bps < floor_margin_bps`
- `discount_bps > max_discount_auto_bps`
- `payment_terms_days > max_net_days_auto`
- Buyer asks for unpriced scope additions or custom SLA commitments beyond standard terms.

Otherwise, the deal proceeds straight to `auto_approved`.

## Three Reciprocal Give-Get Tiers

| Tier | Intent | Typical Give | Required Get |
| --- | --- | --- | --- |
| `option_a` (`Margin-Protective`) | Recommended default | Hold list price or cap discount near auto limit | Split milestones (`50%` kickoff / `50%` UAT) or `Net-30` cap |
| `option_b` (`Balanced Give-Get`) | Commercial compromise | Moderate discount (`min(requested, 10%)` bounded by floor) | `100%` annual upfront payment, `24-month` term, and logo/case-study right |
| `option_c` (`Scope-Adjusted`) | Match buyer budget cap | Target net price aligned to buyer ask | Defer Phase-2 modules / reduce custom scope so unit margin stays at or above floor |

If a counter-offer's raw discount would breach `floor_margin_bps`, the playbook engine tightens the discount automatically (in `25 bps` steps) or removes scope cost so the option clearly displays whether it meets policy floor.

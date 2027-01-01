"""Reciprocal Give-Get counter-offer generator and policy gate evaluator."""

from __future__ import annotations

from .economics import compute_economics, find_max_discount_for_floor, format_bps, format_money_plain
from .models import (
    CounterOffer,
    Currency,
    EconomicsSnapshot,
    GateTrigger,
    ParsedAsk,
    WorkspaceRules,
)


def evaluate_policy_gate(
    *,
    economics: EconomicsSnapshot,
    asks: ParsedAsk,
    rules: WorkspaceRules,
) -> list[GateTrigger]:
    """Return every policy floor or escalation rule triggered by the buyer's raw ask."""
    triggers: list[GateTrigger] = []

    if economics.effective_margin_bps < rules.floor_margin_bps:
        triggers.append(
            GateTrigger(
                code="margin_below_floor",
                severity="high",
                title="Margin below policy floor",
                detail=(
                    f"Effective margin drops to {format_bps(economics.effective_margin_bps)}, "
                    f"below the {format_bps(rules.floor_margin_bps)} workspace floor."
                ),
            )
        )

    if asks.discount_bps > rules.max_discount_auto_bps:
        triggers.append(
            GateTrigger(
                code="discount_above_auto",
                severity="high" if asks.discount_bps >= rules.max_discount_auto_bps + 500 else "medium",
                title="Discount exceeds auto-approve cap",
                detail=(
                    f"Requested {format_bps(asks.discount_bps)} discount exceeds the "
                    f"{format_bps(rules.max_discount_auto_bps)} rep self-approval ceiling."
                ),
            )
        )

    if asks.payment_terms_days > rules.max_net_days_auto:
        triggers.append(
            GateTrigger(
                code="net_days_above_auto",
                severity="medium",
                title="Payment terms exceed Net threshold",
                detail=(
                    f"Net-{asks.payment_terms_days} exceeds auto-approve Net-{rules.max_net_days_auto} "
                    f"and adds {format_money_plain(economics.financing_cost_cents, economics.currency)} "
                    "in working-capital financing cost."
                ),
            )
        )

    if asks.scope_additions:
        triggers.append(
            GateTrigger(
                code="scope_unpriced",
                severity="medium",
                title="Unpriced scope additions requested",
                detail=(
                    f"Detected {len(asks.scope_additions)} unpriced addition(s) estimated at "
                    f"{format_money_plain(asks.scope_addon_cost_cents, economics.currency)} delivery cost."
                ),
            )
        )

    if asks.custom_sla_requested:
        triggers.append(
            GateTrigger(
                code="custom_sla",
                severity="medium",
                title="Custom SLA terms require review",
                detail=f"Non-standard SLA terms flagged: {', '.join(asks.sla_details)}.",
            )
        )

    return triggers


def generate_give_get_offers(
    *,
    currency: Currency,
    list_price_cents: int,
    direct_cost_cents: int,
    asks: ParsedAsk,
    buyer_economics: EconomicsSnapshot,
    rules: WorkspaceRules,
) -> list[CounterOffer]:
    """Generate three deterministic reciprocal Give-Get counter-offer tiers."""
    ref_days = asks.payment_terms_days
    raw_profit = buyer_economics.effective_profit_cents

    # Option A: Margin-Protective (Recommended)
    # Cap discount at auto-approve max (or smaller of ask and 5%), cap terms at Net-30.
    opt_a_target_discount = min(asks.discount_bps, rules.max_discount_auto_bps)
    opt_a_terms = min(asks.payment_terms_days, max(rules.baseline_net_days, 30))
    opt_a_discount = find_max_discount_for_floor(
        currency=currency,
        list_price_cents=list_price_cents,
        direct_cost_cents=direct_cost_cents,
        payment_terms_days=opt_a_terms,
        baseline_net_days=rules.baseline_net_days,
        annual_cost_of_capital_bps=rules.cost_of_capital_bps,
        floor_margin_bps=rules.floor_margin_bps,
        cap_discount_bps=opt_a_target_discount,
        scope_addon_cost_cents=0,
    )
    opt_a_econ = compute_economics(
        currency=currency,
        list_price_cents=list_price_cents,
        direct_cost_cents=direct_cost_cents,
        discount_bps=opt_a_discount,
        payment_terms_days=opt_a_terms,
        baseline_net_days=rules.baseline_net_days,
        annual_cost_of_capital_bps=rules.cost_of_capital_bps,
        floor_margin_bps=rules.floor_margin_bps,
        scope_addon_cost_cents=0,
        reference_payment_days=ref_days,
    )
    opt_a_conditions = [
        f"Payment schedule: 50% at kickoff, 50% at UAT sign-off (Net-{opt_a_terms} max)",
        "Standard MSA and SLA package",
    ]
    if asks.scope_additions:
        opt_a_conditions.append("Keep unpriced Phase-2 add-ons in a separate change order")

    option_a = CounterOffer(
        option_id="option_a",
        label="Hold Rate + Milestones",
        tier="Margin-Protective",
        recommended=True,
        give_summary=(
            "Hold list price"
            if opt_a_discount == 0
            else f"{format_bps(opt_a_discount)} concession ({format_money_plain(opt_a_econ.discount_amount_cents, currency)})"
        ),
        get_summary=(
            f"Milestone billing (50/50) capped at Net-{opt_a_terms}, standard SLA"
        ),
        conditions=opt_a_conditions,
        discount_bps=opt_a_discount,
        payment_terms_days=opt_a_terms,
        term_months=max(12, asks.term_months),
        scope_addon_cost_cents=0,
        includes_logo_rights=False,
        economics=opt_a_econ,
        profit_preserved_cents=opt_a_econ.effective_profit_cents - raw_profit,
        passes_floor=not opt_a_econ.below_floor,
    )

    # Option B: Balanced Give-Get
    # Up to 10% (or buyer ask if lower), strictly tied to upfront annual + multi-year + logo right.
    opt_b_cap = min(max(asks.discount_bps, 0), 1000)
    if asks.discount_bps == 0 and (asks.payment_terms_days > rules.max_net_days_auto or asks.scope_additions):
        opt_b_cap = min(750, rules.max_discount_auto_bps + 250)
    opt_b_terms = 0
    opt_b_discount = find_max_discount_for_floor(
        currency=currency,
        list_price_cents=list_price_cents,
        direct_cost_cents=direct_cost_cents,
        payment_terms_days=opt_b_terms,
        baseline_net_days=rules.baseline_net_days,
        annual_cost_of_capital_bps=rules.cost_of_capital_bps,
        floor_margin_bps=rules.floor_margin_bps,
        cap_discount_bps=opt_b_cap,
        scope_addon_cost_cents=0,
    )
    opt_b_econ = compute_economics(
        currency=currency,
        list_price_cents=list_price_cents,
        direct_cost_cents=direct_cost_cents,
        discount_bps=opt_b_discount,
        payment_terms_days=opt_b_terms,
        baseline_net_days=rules.baseline_net_days,
        annual_cost_of_capital_bps=rules.cost_of_capital_bps,
        floor_margin_bps=rules.floor_margin_bps,
        scope_addon_cost_cents=0,
        reference_payment_days=ref_days,
    )
    opt_b_term = max(24, asks.term_months)
    opt_b_conditions = [
        "100% upfront annual payment upon signature (Net-0)",
        f"{opt_b_term}-month minimum contract commitment",
        "Logo usage and brief customer case study within 90 days",
    ]
    if asks.scope_additions:
        opt_b_conditions.append("Core scope locked; custom integrations scoped separately")

    option_b = CounterOffer(
        option_id="option_b",
        label="Prepay + Multi-Year Trade",
        tier="Balanced Give-Get",
        recommended=False,
        give_summary=(
            f"{format_bps(opt_b_discount)} discount ({format_money_plain(opt_b_econ.discount_amount_cents, currency)})"
            if opt_b_discount > 0
            else "Priority onboarding slot and locked renewal rate"
        ),
        get_summary=f"100% upfront annual payment, {opt_b_term}-month term, logo & case study",
        conditions=opt_b_conditions,
        discount_bps=opt_b_discount,
        payment_terms_days=opt_b_terms,
        term_months=opt_b_term,
        scope_addon_cost_cents=0,
        includes_logo_rights=True,
        economics=opt_b_econ,
        profit_preserved_cents=opt_b_econ.effective_profit_cents - raw_profit,
        passes_floor=not opt_b_econ.below_floor,
    )

    # Option C: Scope-Adjusted
    # Match buyer's budget cap by removing Phase-2/unpriced scope rather than cutting unit rates.
    target_net_cents = buyer_economics.net_price_cents
    target_reduction_cents = max(0, list_price_cents - target_net_cents)
    opt_c_discount = min(asks.discount_bps, 2000)
    # Reduce direct delivery cost proportionally to de-scoped modules to keep unit margin >= floor
    min_required_cost_reduction = max(
        0,
        direct_cost_cents
        - int(
            (target_net_cents * (10_000 - max(rules.floor_margin_bps, buyer_economics.baseline_margin_bps - 200)))
            // 10_000
        ),
    )
    adjusted_direct_cost = max(
        int(list_price_cents * 15 // 100),
        direct_cost_cents - min_required_cost_reduction,
    )
    adjusted_list_price = max(adjusted_direct_cost + 100, list_price_cents - target_reduction_cents)
    opt_c_terms = rules.baseline_net_days
    opt_c_econ = compute_economics(
        currency=currency,
        list_price_cents=adjusted_list_price,
        direct_cost_cents=adjusted_direct_cost,
        discount_bps=0,
        payment_terms_days=opt_c_terms,
        baseline_net_days=rules.baseline_net_days,
        annual_cost_of_capital_bps=rules.cost_of_capital_bps,
        floor_margin_bps=rules.floor_margin_bps,
        scope_addon_cost_cents=0,
        reference_payment_days=ref_days,
    )
    if target_reduction_cents > 0:
        descoped_note = (
            f"Right-size Phase 1 to {format_money_plain(adjusted_list_price, currency)} "
            f"(defer {format_money_plain(target_reduction_cents, currency)} of scope)"
        )
    else:
        descoped_note = "Keep core Phase-1 deliverables only at full unit rate"

    opt_c_conditions = [
        descoped_note,
        "Preserve full hourly/unit rate card with zero rate discounting",
        f"Standard Net-{opt_c_terms} payment terms; Phase 2 opens as an optional SOW",
    ]
    if asks.scope_additions:
        opt_c_conditions.append(
            f"Defer requested add-on(s): {', '.join(asks.scope_additions[:2])}"
        )

    option_c = CounterOffer(
        option_id="option_c",
        label="Phase-1 Scope Reset",
        tier="Scope-Adjusted",
        recommended=False,
        give_summary=(
            f"Match {format_money_plain(adjusted_list_price, currency)} budget cap with zero unit-rate cut"
        ),
        get_summary=(
            f"Defer Phase-2 scope to keep unit margin at {format_bps(opt_c_econ.effective_margin_bps)}"
        ),
        conditions=opt_c_conditions,
        discount_bps=0 if target_reduction_cents > 0 else opt_c_discount,
        payment_terms_days=opt_c_terms,
        term_months=12,
        scope_addon_cost_cents=0,
        includes_logo_rights=False,
        economics=opt_c_econ,
        profit_preserved_cents=opt_c_econ.effective_profit_cents - raw_profit,
        passes_floor=not opt_c_econ.below_floor,
    )

    return [option_a, option_b, option_c]

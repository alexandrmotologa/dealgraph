"""Exact integer-cent and basis-point commercial economics (zero float drift)."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from .models import Currency, EconomicsSnapshot


def round_div(numerator: int, denominator: int) -> int:
    """Compute round-half-up integer division using exact Decimal arithmetic."""
    if denominator <= 0:
        raise ValueError("denominator must be positive")
    result = (Decimal(numerator) / Decimal(denominator)).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP
    )
    return int(result)


def format_money_plain(cents: int, currency: Currency) -> str:
    """Format integer minor units as plain text (e.g. 'EUR 48,000.00' or '-EUR 1,250.50')."""
    sign = "-" if cents < 0 else ""
    abs_cents = abs(cents)
    major = abs_cents // 100
    minor = abs_cents % 100
    return f"{sign}{currency} {major:,}.{minor:02d}"


def format_bps(bps: int) -> str:
    """Format basis points as percentage text with one decimal (e.g. 4200 -> '42.0%')."""
    sign = "-" if bps < 0 else ""
    abs_bps = abs(bps)
    whole = abs_bps // 100
    tenth = round_div(abs_bps % 100, 10)
    if tenth == 10:
        whole += 1
        tenth = 0
    return f"{sign}{whole}.{tenth}%"


def compute_financing_cost_cents(
    net_price_cents: int,
    payment_terms_days: int,
    baseline_net_days: int,
    annual_cost_of_capital_bps: int,
) -> int:
    """Working-capital financing cost for days extended beyond baseline_net_days."""
    extra_days = max(0, payment_terms_days - baseline_net_days)
    if extra_days == 0 or net_price_cents <= 0 or annual_cost_of_capital_bps <= 0:
        return 0
    return round_div(
        net_price_cents * annual_cost_of_capital_bps * extra_days,
        10_000 * 365,
    )


def compute_economics(
    *,
    currency: Currency,
    list_price_cents: int,
    direct_cost_cents: int,
    discount_bps: int,
    payment_terms_days: int,
    baseline_net_days: int,
    annual_cost_of_capital_bps: int,
    floor_margin_bps: int,
    scope_addon_cost_cents: int = 0,
    reference_payment_days: int | None = None,
) -> EconomicsSnapshot:
    """Compute exact margin waterfall and working-capital economics in integer cents."""
    if list_price_cents <= 0:
        raise ValueError("list_price_cents must be greater than 0")
    if direct_cost_cents < 0 or direct_cost_cents >= list_price_cents:
        raise ValueError("direct_cost_cents must be between 0 and list_price_cents - 1")
    if discount_bps < 0 or discount_bps > 9000:
        raise ValueError("discount_bps must be between 0 and 9000")
    if payment_terms_days < 0 or payment_terms_days > 365:
        raise ValueError("payment_terms_days must be between 0 and 365")
    if scope_addon_cost_cents < 0:
        raise ValueError("scope_addon_cost_cents must be non-negative")

    baseline_profit_cents = list_price_cents - direct_cost_cents
    baseline_margin_bps = round_div(baseline_profit_cents * 10_000, list_price_cents)

    discount_amount_cents = round_div(list_price_cents * discount_bps, 10_000)
    net_price_cents = list_price_cents - discount_amount_cents
    if net_price_cents <= 0:
        raise ValueError("net_price_cents must be greater than 0")

    extra_days = max(0, payment_terms_days - baseline_net_days)
    financing_cost_cents = compute_financing_cost_cents(
        net_price_cents=net_price_cents,
        payment_terms_days=payment_terms_days,
        baseline_net_days=baseline_net_days,
        annual_cost_of_capital_bps=annual_cost_of_capital_bps,
    )

    cashflow_saved_cents = 0
    if reference_payment_days is not None and reference_payment_days > payment_terms_days:
        ref_cost = compute_financing_cost_cents(
            net_price_cents=net_price_cents,
            payment_terms_days=reference_payment_days,
            baseline_net_days=baseline_net_days,
            annual_cost_of_capital_bps=annual_cost_of_capital_bps,
        )
        cashflow_saved_cents = max(0, ref_cost - financing_cost_cents)

    total_cost_cents = direct_cost_cents + scope_addon_cost_cents + financing_cost_cents
    effective_profit_cents = net_price_cents - total_cost_cents
    effective_margin_bps = round_div(effective_profit_cents * 10_000, net_price_cents)

    profit_delta_cents = effective_profit_cents - baseline_profit_cents
    profit_erosion_bps = round_div(
        (baseline_profit_cents - effective_profit_cents) * 10_000,
        baseline_profit_cents,
    )

    break_even_deals_bps: int | None = None
    if effective_profit_cents > 0:
        break_even_deals_bps = round_div(baseline_profit_cents * 10_000, effective_profit_cents)

    return EconomicsSnapshot(
        currency=currency,
        list_price_cents=list_price_cents,
        direct_cost_cents=direct_cost_cents,
        scope_addon_cost_cents=scope_addon_cost_cents,
        baseline_profit_cents=baseline_profit_cents,
        baseline_margin_bps=baseline_margin_bps,
        discount_bps=discount_bps,
        discount_amount_cents=discount_amount_cents,
        net_price_cents=net_price_cents,
        payment_terms_days=payment_terms_days,
        baseline_net_days=baseline_net_days,
        extra_days=extra_days,
        annual_cost_of_capital_bps=annual_cost_of_capital_bps,
        financing_cost_cents=financing_cost_cents,
        cashflow_saved_cents=cashflow_saved_cents,
        total_cost_cents=total_cost_cents,
        effective_profit_cents=effective_profit_cents,
        effective_margin_bps=effective_margin_bps,
        profit_delta_cents=profit_delta_cents,
        profit_erosion_bps=profit_erosion_bps,
        break_even_deals_bps=break_even_deals_bps,
        floor_margin_bps=floor_margin_bps,
        below_floor=effective_margin_bps < floor_margin_bps,
    )


def find_max_discount_for_floor(
    *,
    currency: Currency,
    list_price_cents: int,
    direct_cost_cents: int,
    payment_terms_days: int,
    baseline_net_days: int,
    annual_cost_of_capital_bps: int,
    floor_margin_bps: int,
    cap_discount_bps: int,
    scope_addon_cost_cents: int = 0,
) -> int:
    """Find largest discount (in 25 bps steps) that still meets floor_margin_bps."""
    step = 25
    best = 0
    capped = max(0, min(cap_discount_bps, 9000))
    # Binary-safe downward walk from capped
    candidate = (capped // step) * step
    while candidate >= 0:
        snap = compute_economics(
            currency=currency,
            list_price_cents=list_price_cents,
            direct_cost_cents=direct_cost_cents,
            discount_bps=candidate,
            payment_terms_days=payment_terms_days,
            baseline_net_days=baseline_net_days,
            annual_cost_of_capital_bps=annual_cost_of_capital_bps,
            floor_margin_bps=floor_margin_bps,
            scope_addon_cost_cents=scope_addon_cost_cents,
        )
        if not snap.below_floor:
            best = candidate
            break
        candidate -= step
    return best

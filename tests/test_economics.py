"""Exact integer-cent margin math and working-capital tests."""

from __future__ import annotations

import pytest

from dealgraph.economics import (
    compute_economics,
    compute_financing_cost_cents,
    find_max_discount_for_floor,
    format_bps,
    format_money_plain,
)


def test_discount_20pct_on_40pct_margin_halves_profit():
    snap = compute_economics(
        currency="EUR",
        list_price_cents=10_000_000,  # EUR 100,000.00
        direct_cost_cents=6_000_000,  # EUR 60,000.00 (40% margin)
        discount_bps=2000,  # 20%
        payment_terms_days=15,
        baseline_net_days=15,
        annual_cost_of_capital_bps=800,
        floor_margin_bps=3000,
    )
    assert snap.baseline_margin_bps == 4000
    assert snap.net_price_cents == 8_000_000
    assert snap.financing_cost_cents == 0
    assert snap.effective_profit_cents == 2_000_000
    assert snap.effective_margin_bps == 2500
    assert snap.profit_erosion_bps == 5000  # 50% of profit erased
    assert snap.break_even_deals_bps == 20000  # 2.00x deals needed
    assert snap.below_floor is True


def test_german_saas_net90_financing_and_margin():
    snap = compute_economics(
        currency="EUR",
        list_price_cents=4_800_000,  # EUR 48,000.00
        direct_cost_cents=2_784_000,  # EUR 27,840.00 (42.0% margin)
        discount_bps=2500,  # 25% -> net 36,000.00
        payment_terms_days=90,
        baseline_net_days=15,
        annual_cost_of_capital_bps=800,
        floor_margin_bps=3000,
    )
    assert snap.baseline_margin_bps == 4200
    assert snap.net_price_cents == 3_600_000
    assert snap.extra_days == 75
    expected_fin = compute_financing_cost_cents(3_600_000, 90, 15, 800)
    # 36,000 * 0.08 * 75 / 365 = 591.78 EUR = 59178 cents
    assert expected_fin == 59_178
    assert snap.financing_cost_cents == 59_178
    assert snap.effective_profit_cents == 3_600_000 - 2_784_000 - 59_178
    assert snap.below_floor is True
    assert format_bps(snap.effective_margin_bps) == "21.0%"


def test_max_discount_for_floor_stays_compliant():
    max_bps = find_max_discount_for_floor(
        currency="EUR",
        list_price_cents=4_800_000,
        direct_cost_cents=2_784_000,
        payment_terms_days=0,
        baseline_net_days=15,
        annual_cost_of_capital_bps=800,
        floor_margin_bps=3000,
        cap_discount_bps=2500,
    )
    snap = compute_economics(
        currency="EUR",
        list_price_cents=4_800_000,
        direct_cost_cents=2_784_000,
        discount_bps=max_bps,
        payment_terms_days=0,
        baseline_net_days=15,
        annual_cost_of_capital_bps=800,
        floor_margin_bps=3000,
    )
    assert snap.below_floor is False
    assert snap.effective_margin_bps >= 3000


def test_formatters_and_bounds():
    assert format_money_plain(4_800_050, "EUR") == "EUR 48,000.50"
    assert format_money_plain(-125_000, "GBP") == "-GBP 1,250.00"
    with pytest.raises(ValueError):
        compute_economics(
            currency="USD",
            list_price_cents=0,
            direct_cost_cents=0,
            discount_bps=0,
            payment_terms_days=15,
            baseline_net_days=15,
            annual_cost_of_capital_bps=800,
            floor_margin_bps=3000,
        )

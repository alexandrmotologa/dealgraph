"""Parser, policy gate, Give-Get matrix, and CSV formula safety tests."""

from __future__ import annotations

from dealgraph.economics import compute_economics
from dealgraph.exporters import sanitize_csv_cell
from dealgraph.parser import parse_buyer_message
from dealgraph.playbook import evaluate_policy_gate, generate_give_get_offers
from dealgraph.seed import SCENARIO_PRESETS
from dealgraph.storage import default_rules


def test_parse_discount_and_net90_email():
    sc = SCENARIO_PRESETS[0]
    parsed = parse_buyer_message(sc.buyer_message, list_price_cents=sc.list_price_cents)
    assert parsed.discount_bps == 2500
    assert parsed.payment_terms_days == 90
    assert parsed.urgency_signal is not None


def test_parse_scope_creep_and_sla():
    sc = SCENARIO_PRESETS[1]
    parsed = parse_buyer_message(sc.buyer_message, list_price_cents=sc.list_price_cents)
    assert parsed.payment_terms_days == 60
    assert parsed.custom_sla_requested is True
    assert len(parsed.scope_additions) >= 2
    assert parsed.scope_addon_cost_cents > 0


def test_parse_upfront_multi_year_case_study():
    sc = SCENARIO_PRESETS[2]
    parsed = parse_buyer_message(sc.buyer_message, list_price_cents=sc.list_price_cents)
    assert parsed.discount_bps == 500
    assert parsed.upfront_offered is True
    assert parsed.payment_terms_days == 0
    assert parsed.term_months == 24
    assert parsed.multi_year_offered is True
    assert parsed.case_study_offered is True


def test_give_get_matrix_preserves_profit_and_triggers_gate():
    rules = default_rules("default")
    sc = SCENARIO_PRESETS[0]
    asks = parse_buyer_message(sc.buyer_message, list_price_cents=sc.list_price_cents)
    econ = compute_economics(
        currency=sc.currency,
        list_price_cents=sc.list_price_cents,
        direct_cost_cents=sc.direct_cost_cents,
        discount_bps=asks.discount_bps,
        payment_terms_days=asks.payment_terms_days,
        baseline_net_days=rules.baseline_net_days,
        annual_cost_of_capital_bps=rules.cost_of_capital_bps,
        floor_margin_bps=rules.floor_margin_bps,
        scope_addon_cost_cents=asks.scope_addon_cost_cents,
    )
    triggers = evaluate_policy_gate(economics=econ, asks=asks, rules=rules)
    codes = {t.code for t in triggers}
    assert "margin_below_floor" in codes
    assert "discount_above_auto" in codes
    assert "net_days_above_auto" in codes

    offers = generate_give_get_offers(
        currency=sc.currency,
        list_price_cents=sc.list_price_cents,
        direct_cost_cents=sc.direct_cost_cents,
        asks=asks,
        buyer_economics=econ,
        rules=rules,
    )
    assert len(offers) == 3
    assert offers[0].recommended is True
    assert offers[0].profit_preserved_cents > 0
    assert offers[1].profit_preserved_cents > 0
    assert all(o.passes_floor for o in offers)


def test_csv_formula_sanitization():
    assert sanitize_csv_cell("=SUM(A1:A2)") == "'=SUM(A1:A2)"
    assert sanitize_csv_cell("+cmd|calc") == "'+cmd|calc"
    assert sanitize_csv_cell("@evil") == "'@evil"
    assert sanitize_csv_cell("-10%") == "'-10%"
    assert sanitize_csv_cell("Nordwerk GmbH") == "Nordwerk GmbH"


def test_parser_ignores_non_payment_in_x_days():
    parsed = parse_buyer_message(
        "We hope to go live in 30 days once procurement finishes review.",
        baseline_net_days=15,
    )
    assert parsed.payment_terms_days == 15


def test_playbook_honors_custom_give_get_rules():
    rules = default_rules("custom")
    for r in rules.give_get_rules:
        if r.rule_id == "discount-prepay":
            r.max_discount_bps = 600
            r.get_summary = "Custom 36-month prepay commitment"
    sc = SCENARIO_PRESETS[0]
    asks = parse_buyer_message(sc.buyer_message, list_price_cents=sc.list_price_cents)
    econ = compute_economics(
        currency=sc.currency,
        list_price_cents=sc.list_price_cents,
        direct_cost_cents=sc.direct_cost_cents,
        discount_bps=asks.discount_bps,
        payment_terms_days=asks.payment_terms_days,
        baseline_net_days=rules.baseline_net_days,
        annual_cost_of_capital_bps=rules.cost_of_capital_bps,
        floor_margin_bps=rules.floor_margin_bps,
        scope_addon_cost_cents=asks.scope_addon_cost_cents,
    )
    offers = generate_give_get_offers(
        currency=sc.currency,
        list_price_cents=sc.list_price_cents,
        direct_cost_cents=sc.direct_cost_cents,
        asks=asks,
        buyer_economics=econ,
        rules=rules,
    )
    opt_b = offers[1]
    assert opt_b.discount_bps <= 600
    assert opt_b.get_summary == "Custom 36-month prepay commitment"


def test_zero_discount_reply_avoids_zero_percent_phrasing():
    from dealgraph.reply import build_deterministic_reply

    rules = default_rules("default")
    sc = SCENARIO_PRESETS[1]
    asks = parse_buyer_message(sc.buyer_message, list_price_cents=sc.list_price_cents)
    econ = compute_economics(
        currency=sc.currency,
        list_price_cents=sc.list_price_cents,
        direct_cost_cents=sc.direct_cost_cents,
        discount_bps=asks.discount_bps,
        payment_terms_days=asks.payment_terms_days,
        baseline_net_days=rules.baseline_net_days,
        annual_cost_of_capital_bps=rules.cost_of_capital_bps,
        floor_margin_bps=rules.floor_margin_bps,
        scope_addon_cost_cents=asks.scope_addon_cost_cents,
    )
    offers = generate_give_get_offers(
        currency=sc.currency,
        list_price_cents=sc.list_price_cents,
        direct_cost_cents=sc.direct_cost_cents,
        asks=asks,
        buyer_economics=econ,
        rules=rules,
    )
    _subject, body = build_deterministic_reply(
        client_name=sc.client_name,
        deal_title=sc.deal_title,
        sender_name="Desk",
        status="awaiting_vp_approval",
        buyer_economics=econ,
        asks=asks,
        selected_offer=offers[0],
        counter_offers=offers,
    )
    assert "0.0% rate reduction" not in body


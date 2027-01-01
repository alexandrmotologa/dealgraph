"""Formula-safe CSV and Markdown A4 deal approval memo exporters."""

from __future__ import annotations

import csv
import io

from .economics import format_bps, format_money_plain
from .models import DealRecord

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_csv_cell(value: object) -> str:
    text = "" if value is None else str(value)
    if text.startswith(_FORMULA_PREFIXES):
        return f"'{text}"
    return text


def export_deals_csv(deals: list[DealRecord]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "deal_id",
            "created_at",
            "client_name",
            "deal_title",
            "currency",
            "status",
            "list_price",
            "direct_cost",
            "requested_discount",
            "requested_net_days",
            "financing_cost",
            "buyer_ask_margin",
            "selected_option",
            "profit_preserved",
            "approver_name",
        ]
    )
    for d in deals:
        e = d.economics
        writer.writerow(
            [
                sanitize_csv_cell(d.deal_id),
                sanitize_csv_cell(d.created_at),
                sanitize_csv_cell(d.client_name),
                sanitize_csv_cell(d.deal_title),
                sanitize_csv_cell(d.currency),
                sanitize_csv_cell(d.status),
                sanitize_csv_cell(format_money_plain(d.list_price_cents, d.currency)),
                sanitize_csv_cell(format_money_plain(d.direct_cost_cents, d.currency)),
                sanitize_csv_cell(format_bps(d.parsed_asks.discount_bps)),
                sanitize_csv_cell(f"Net-{d.parsed_asks.payment_terms_days}"),
                sanitize_csv_cell(format_money_plain(e.financing_cost_cents, d.currency)),
                sanitize_csv_cell(format_bps(e.effective_margin_bps)),
                sanitize_csv_cell(d.selected_option or "pending"),
                sanitize_csv_cell(format_money_plain(d.profit_preserved_cents, d.currency)),
                sanitize_csv_cell(d.approver_name or ""),
            ]
        )
    return buf.getvalue()


def build_deal_memo_markdown(deal: DealRecord) -> str:
    e = deal.economics
    cur = deal.currency
    triggers_md = (
        "\n".join(f"- **{t.title}** ({t.severity}): {t.detail}" for t in deal.gate_triggers)
        if deal.gate_triggers
        else "- No policy gate triggers fired."
    )
    offers_md = "\n".join(
        [
            (
                f"### {o.label} ({o.tier})\n"
                f"- Give: {o.give_summary}\n"
                f"- Get: {o.get_summary}\n"
                f"- Net Price: {format_money_plain(o.economics.net_price_cents, cur)}\n"
                f"- Effective Margin: {format_bps(o.economics.effective_margin_bps)}\n"
                f"- Profit Preserved vs Buyer Ask: {format_money_plain(o.profit_preserved_cents, cur)}\n"
                f"- Policy Floor: {'PASS' if o.passes_floor else 'BREACH'}\n"
            )
            for o in deal.counter_offers
        ]
    )
    return (
        f"# Deal Approval Memo: {deal.deal_title or deal.client_name}\n\n"
        f"- **Deal ID**: `{deal.deal_id}`\n"
        f"- **Client**: {deal.client_name}\n"
        f"- **Status**: `{deal.status}`\n"
        f"- **Selected Option**: `{deal.selected_option or 'pending'}`\n"
        f"- **Approver**: {deal.approver_name or 'Pending review'}\n"
        f"- **Profit Preserved**: {format_money_plain(deal.profit_preserved_cents, cur)}\n\n"
        "## Economics Summary\n\n"
        "| Metric | Value |\n"
        "| --- | --- |\n"
        f"| List Price | {format_money_plain(e.list_price_cents, cur)} |\n"
        f"| Direct Cost | {format_money_plain(e.direct_cost_cents, cur)} |\n"
        f"| Unpriced Scope Estimate | {format_money_plain(e.scope_addon_cost_cents, cur)} |\n"
        f"| Baseline Profit / Margin | {format_money_plain(e.baseline_profit_cents, cur)} ({format_bps(e.baseline_margin_bps)}) |\n"
        f"| Buyer Ask Net Price | {format_money_plain(e.net_price_cents, cur)} ({format_bps(e.discount_bps)} discount) |\n"
        f"| Working-Capital Cost (Net-{e.payment_terms_days}) | {format_money_plain(e.financing_cost_cents, cur)} |\n"
        f"| Buyer Ask Effective Profit / Margin | {format_money_plain(e.effective_profit_cents, cur)} ({format_bps(e.effective_margin_bps)}) |\n"
        f"| Floor Margin Threshold | {format_bps(e.floor_margin_bps)} |\n\n"
        "## Policy Gate Triggers\n\n"
        f"{triggers_md}\n\n"
        "## Reciprocal Give-Get Options\n\n"
        f"{offers_md}\n"
        "## Diplomatic Reply Draft\n\n"
        f"Subject: {deal.reply_subject or ''}\n\n"
        f"{deal.draft_reply or ''}\n"
    )

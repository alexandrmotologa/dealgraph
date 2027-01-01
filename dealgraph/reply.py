"""Diplomatic negotiation email composer with optional LLM tone refinement."""

from __future__ import annotations

import logging
from typing import Literal

import httpx

from .config import Settings
from .economics import format_bps, format_money_plain
from .models import CounterOffer, DealStatus, EconomicsSnapshot, ParsedAsk

logger = logging.getLogger("dealgraph.reply")

ReplySource = Literal["deterministic", "openai", "anthropic"]


def build_deterministic_reply(
    *,
    client_name: str,
    deal_title: str,
    sender_name: str,
    status: DealStatus,
    buyer_economics: EconomicsSnapshot,
    asks: ParsedAsk,
    selected_offer: CounterOffer | None,
    counter_offers: list[CounterOffer],
    approver_name: str | None = None,
    approval_note: str | None = None,
) -> tuple[str, str]:
    """Generate a crisp, diplomatic plain-text negotiation subject and reply body."""
    title_label = deal_title or f"{client_name} Commercial Proposal"
    subject = f"Re: {title_label} - Commercial Terms Proposal"
    cur = buyer_economics.currency

    if status == "rejected":
        body = (
            f"Hello {client_name} team,\n\n"
            "Thank you for sharing your updated budget parameters for "
            f"{title_label}. After reviewing the requested terms "
            f"({format_bps(asks.discount_bps)} discount and Net-{asks.payment_terms_days} payment) "
            "with our finance and delivery leads, we cannot meet that structure while preserving "
            "the staffing and quality commitments built into the proposal.\n\n"
            "If your team would like to revisit a smaller Phase-1 scope aligned to your target "
            f"envelope of {format_money_plain(buyer_economics.net_price_cents, cur)}, "
            "we would be glad to prepare a revised statement of work.\n\n"
            f"Best regards,\n{sender_name}"
        )
        return subject, body

    if status in ("auto_approved", "vp_approved") and selected_offer is None:
        approval_line = (
            f"Our commercial leadership ({approver_name}) has cleared the requested terms."
            if approver_name
            else "The requested terms fall within our standard commercial policy."
        )
        note_block = f"\nNote from approval review: {approval_note}\n" if approval_note else ""
        body = (
            f"Hello {client_name} team,\n\n"
            f"Thank you for moving quickly on {title_label}. {approval_line}\n\n"
            "Confirmed summary:\n"
            f"- Net contract value: {format_money_plain(buyer_economics.net_price_cents, cur)} "
            f"({format_bps(buyer_economics.discount_bps)} off list)\n"
            f"- Payment terms: Net-{buyer_economics.payment_terms_days}\n"
            f"{note_block}\n"
            "Please confirm your billing contact and legal signatory so we can send the final "
            "order form for execution.\n\n"
            f"Best regards,\n{sender_name}"
        )
        return subject, body

    # Counter-offer reply (either VP-approved option or recommended preview while paused)
    chosen = selected_offer or counter_offers[0]
    alternatives = [o for o in counter_offers if o.option_id != chosen.option_id]
    conditions_lines = "\n".join(f"- {cond}" for cond in chosen.conditions)

    alt_block = ""
    if alternatives:
        alt_lines = "\n".join(
            f"- {o.label}: {o.give_summary} in exchange for {o.get_summary.lower()}."
            for o in alternatives[:2]
        )
        alt_block = f"\n\nAlternative structures if preferred:\n{alt_lines}"

    closing_status = (
        f"Approved by {approver_name} for immediate signature."
        if approver_name and status == "vp_counter_offered"
        else "Pending final commercial sign-off once we align on the preferred structure."
    )
    note_line = f"\nApproval guidance: {approval_note}" if approval_note else ""

    ask_parts: list[str] = []
    if asks.discount_bps > 0:
        ask_parts.append(f"a {format_bps(asks.discount_bps)} rate reduction")
    if asks.payment_terms_days > buyer_economics.baseline_net_days:
        ask_parts.append(f"Net-{asks.payment_terms_days} payment terms")
    if asks.scope_additions:
        ask_parts.append("additional unpriced scope items")
    if asks.custom_sla_requested:
        ask_parts.append("non-standard SLA commitments")
    if not ask_parts:
        ask_phrase = "revising our standard commercial terms"
    elif len(ask_parts) == 1:
        ask_phrase = f"granting {ask_parts[0]}"
    else:
        ask_phrase = f"combining {', '.join(ask_parts[:-1])} with {ask_parts[-1]}"

    body = (
        f"Hello {client_name} team,\n\n"
        f"Thank you for your candid feedback on {title_label}. We want to help close this "
        "smoothly while keeping our delivery commitments and team allocation intact.\n\n"
        f"Rather than {ask_phrase}, here is the balanced path we can commit to "
        f"({chosen.label} - {chosen.tier}):\n\n"
        f"- Investment: {format_money_plain(chosen.economics.net_price_cents, cur)}\n"
        f"- Our give: {chosen.give_summary}\n"
        f"- Paired commitment: {chosen.get_summary}\n\n"
        "Key terms:\n"
        f"{conditions_lines}"
        f"{alt_block}\n\n"
        f"{closing_status}{note_line}\n\n"
        "Let us know which option fits your finance team best and I will turn around the updated "
        "order form the same day.\n\n"
        f"Best regards,\n{sender_name}"
    )
    return subject, body


def maybe_refine_reply_with_llm(
    *,
    settings: Settings,
    subject: str,
    deterministic_body: str,
) -> tuple[str, str, ReplySource]:
    """Optionally polish email tone with OpenAI or Anthropic without changing any numbers."""
    if not settings.has_llm_key:
        return subject, deterministic_body, "deterministic"

    prompt = (
        "Polish the tone of the B2B negotiation email below so it sounds concise, warm, and "
        "executive. Preserve every currency figure, percentage, Net-XX day term, bullet condition, "
        "and closing intent verbatim. Do not add em dashes or markdown formatting.\n\n"
        f"DRAFT:\n{deterministic_body}"
    )

    try:
        if settings.openai_api_key:
            with httpx.Client(timeout=8.0) as client:
                resp = client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                    json={
                        "model": settings.openai_model,
                        "temperature": 0.2,
                        "max_tokens": 500,
                        "messages": [
                            {"role": "system", "content": "You are a senior B2B deal-desk editor."},
                            {"role": "user", "content": prompt},
                        ],
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                text = (
                    data.get("choices", [{}])[0]
                    .get("message", {})
                    .get("content", "")
                    .strip()
                )
                if text and len(text) > 40:
                    return subject, text, "openai"

        if settings.anthropic_api_key:
            with httpx.Client(timeout=8.0) as client:
                resp = client.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={
                        "x-api-key": settings.anthropic_api_key,
                        "anthropic-version": "2023-06-01",
                    },
                    json={
                        "model": settings.anthropic_model,
                        "max_tokens": 500,
                        "temperature": 0.2,
                        "messages": [{"role": "user", "content": prompt}],
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                blocks = data.get("content", [])
                text = blocks[0].get("text", "").strip() if blocks else ""
                if text and len(text) > 40:
                    return subject, text, "anthropic"
    except Exception as exc:
        logger.warning("llm_refine_fallback", extra={"error_type": type(exc).__name__})

    return subject, deterministic_body, "deterministic"

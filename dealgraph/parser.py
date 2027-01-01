"""Deterministic parser extracting buyer concession asks from email text."""

from __future__ import annotations

import re
from decimal import Decimal

from .config import MAX_DISCOUNT_BPS, MAX_PAYMENT_DAYS
from .models import ParsedAsk

DISCOUNT_PATTERNS = (
    re.compile(
        r"(?i)(?:discount|reduction|off|cut|lower|rebate|price\s+drop)\D{0,24}?(\d{1,2}(?:\.\d{1,2})?)\s*%"
    ),
    re.compile(
        r"(?i)(\d{1,2}(?:\.\d{1,2})?)\s*%\s*(?:discount|off|reduction|price\s+cut|lower|less)"
    ),
    re.compile(r"(?i)-\s*(\d{1,2}(?:\.\d{1,2})?)\s*%"),
)

NET_DAYS_RE = re.compile(r"(?i)\bnet[\s-]?(\d{1,3})\b")
PAY_DAYS_RE = re.compile(
    r"(?i)(?:payment\s+terms?|payable\s+in|pay\s+within|due\s+in|invoices?\s+in)\s+(\d{1,3})\s*days"
)
UPFRONT_RE = re.compile(
    r"(?i)\b(?:100%\s+upfront|pay\s+upfront|annual\s+prepay(?:ment)?|prepaid\s+annually|paid\s+upfront|upfront\s+annual)\b"
)
TERM_MONTHS_RE = re.compile(r"(?i)\b(12|18|24|30|36)[\s-]?(?:month|mo)\b")
TERM_YEARS_RE = re.compile(r"(?i)\b([23])[\s-]?year\b")
CASE_STUDY_RE = re.compile(
    r"(?i)\b(?:case\s+study|logo\s+rights?|public\s+reference|press\s+release|reference\s+customer)\b"
)
BUDGET_CAP_RE = re.compile(
    r"(?i)(?:budget\s+(?:is|cap|ceiling|of)|capped\s+at|cannot\s+exceed|max(?:imum)?\s+(?:budget|spend)\s*(?:of)?)\s*(?:eur|usd|gbp|€|\$|£)?\s*(\d{1,3}(?:[.,]\d{3})+|\d{4,7})(?:[.,](\d{2}))?"
)
URGENCY_RE = re.compile(
    r"(?i)\b(sign\s+this\s+week|close\s+this\s+week|end\s+of\s+(?:the\s+)?(?:month|quarter)|eom|eoq|today|by\s+friday|board\s+meeting)\b"
)

SCOPE_KEYWORDS: tuple[tuple[str, str, int], ...] = (
    (r"(?i)\bsso\b|\bsaml\b|\bscim\b", "SSO / SAML enterprise integration", 380000),
    (r"(?i)\bcustom\s+api\b|\bwebhook\s+sync\b|\berp\s+integration\b|\bsap\s+connector\b", "Custom ERP / API connector", 550000),
    (r"(?i)\bdata\s+migration\b|\blegacy\s+migration\b", "Historical data migration", 420000),
    (r"(?i)\bonboarding\b|\btraining\s+workshop|\benablement\s+sessions?\b", "Dedicated onboarding and workshops", 240000),
    (r"(?i)\bphase[\s-]?2\b|\bextra\s+module|\badditional\s+workflow|\bextra\s+dashboard", "Additional Phase-2 module", 480000),
    (r"(?i)\bdedicated\s+pm\b|\bdedicated\s+architect\b|\bwhite[\s-]?glove\b", "Dedicated delivery lead", 320000),
    (r"(?i)\baudit\s+log|\bsoc\s?2\s+custom|\bpen[\s-]?test", "Custom security/audit deliverable", 300000),
)

SLA_KEYWORDS: tuple[tuple[str, str], ...] = (
    (r"(?i)\b99\.99\s*%", "99.99% uptime SLA guarantee"),
    (r"(?i)\b24/7\b|\b24x7\b", "24/7 critical incident support"),
    (r"(?i)\b15[\s-]?(?:min|minute)\s+response|\b1[\s-]?hour\s+sla", "Expedited P1 response SLA"),
    (r"(?i)\bpenalt(?:y|ies)\b|\bliquidated\s+damages\b|\bsla\s+credits?\b", "Financial SLA credit / penalty clause"),
    (r"(?i)\bcustom\s+sla\b", "Non-standard custom SLA terms"),
)


def _to_bps(percent_str: str) -> int:
    bps = int((Decimal(percent_str) * Decimal("100")).quantize(Decimal("1")))
    return max(0, min(bps, MAX_DISCOUNT_BPS))


def _parse_budget_cents(whole_str: str, frac_str: str | None) -> int:
    cleaned = whole_str.replace(",", "").replace(".", "")
    major = int(cleaned)
    minor = int(frac_str) if frac_str else 0
    return major * 100 + minor


def parse_buyer_message(
    message: str,
    *,
    baseline_net_days: int = 15,
    list_price_cents: int | None = None,
    discount_override_bps: int | None = None,
    payment_days_override: int | None = None,
    scope_addon_cost_override_cents: int | None = None,
) -> ParsedAsk:
    """Parse structured negotiation asks from raw buyer pushback text."""
    text = message.strip()
    signals: list[str] = []

    discount_bps = 0
    requested_discount_raw: str | None = None
    for pat in DISCOUNT_PATTERNS:
        m = pat.search(text)
        if m:
            discount_bps = _to_bps(m.group(1))
            requested_discount_raw = m.group(0).strip()
            signals.append(f"Discount ask: {m.group(1)}%")
            break

    # Check budget cap inference when explicit discount % is absent
    budget_cap_cents: int | None = None
    bm = BUDGET_CAP_RE.search(text)
    if bm:
        parsed_cap = _parse_budget_cents(bm.group(1), bm.group(2))
        if parsed_cap > 0 and (list_price_cents is None or parsed_cap < list_price_cents):
            budget_cap_cents = parsed_cap
            signals.append(f"Budget cap detected: {bm.group(1)}")
            if discount_bps == 0 and list_price_cents and list_price_cents > 0:
                implied = int(
                    (
                        Decimal(list_price_cents - parsed_cap)
                        * Decimal("10000")
                        / Decimal(list_price_cents)
                    ).quantize(Decimal("1"))
                )
                discount_bps = max(0, min(implied, MAX_DISCOUNT_BPS))
                requested_discount_raw = f"Implied from budget cap ({bm.group(0).strip()})"

    if discount_override_bps is not None:
        discount_bps = max(0, min(discount_override_bps, MAX_DISCOUNT_BPS))
        if requested_discount_raw is None and discount_bps > 0:
            requested_discount_raw = f"Manual override ({discount_bps / 100:.1f}%)"

    # Payment terms
    payment_terms_days = baseline_net_days
    payment_terms_raw: str | None = None
    upfront_offered = bool(UPFRONT_RE.search(text))
    if upfront_offered:
        payment_terms_days = 0
        payment_terms_raw = "100% upfront annual"
        signals.append("Buyer offers upfront payment")

    nm = NET_DAYS_RE.search(text)
    pm = PAY_DAYS_RE.search(text)
    if nm:
        payment_terms_days = max(0, min(int(nm.group(1)), MAX_PAYMENT_DAYS))
        payment_terms_raw = nm.group(0).strip()
        upfront_offered = payment_terms_days == 0
        signals.append(f"Payment terms: Net-{payment_terms_days}")
    elif pm:
        payment_terms_days = max(0, min(int(pm.group(1)), MAX_PAYMENT_DAYS))
        payment_terms_raw = pm.group(0).strip()
        upfront_offered = payment_terms_days == 0
        signals.append(f"Payment terms: Net-{payment_terms_days}")

    if payment_days_override is not None:
        payment_terms_days = max(0, min(payment_days_override, MAX_PAYMENT_DAYS))
        upfront_offered = payment_terms_days == 0
        if payment_terms_raw is None:
            payment_terms_raw = f"Manual override (Net-{payment_terms_days})"

    # Term length
    term_months = 12
    multi_year_offered = False
    tm = TERM_MONTHS_RE.search(text)
    ty = TERM_YEARS_RE.search(text)
    if tm:
        term_months = int(tm.group(1))
        multi_year_offered = term_months >= 24
        if multi_year_offered:
            signals.append(f"Multi-year term offered: {term_months} months")
    elif ty:
        term_months = int(ty.group(1)) * 12
        multi_year_offered = term_months >= 24
        signals.append(f"Multi-year term offered: {term_months} months")

    # Scope additions
    scope_additions: list[str] = []
    inferred_scope_cost = 0
    for pattern, label, est_cents in SCOPE_KEYWORDS:
        if re.search(pattern, text):
            scope_additions.append(label)
            inferred_scope_cost += est_cents
    if scope_additions:
        # Scale default addon estimates proportionally for smaller/larger deals
        if list_price_cents is not None and list_price_cents < 2_500_000:
            scale = Decimal(list_price_cents) / Decimal(4_800_000)
            inferred_scope_cost = max(
                50_000, int((Decimal(inferred_scope_cost) * scale).quantize(Decimal("1")))
            )
        signals.append(f"Unpriced scope asks: {len(scope_additions)}")

    scope_addon_cost_cents = (
        scope_addon_cost_override_cents
        if scope_addon_cost_override_cents is not None
        else inferred_scope_cost
    )

    # Custom SLA
    sla_details: list[str] = []
    for pattern, label in SLA_KEYWORDS:
        if re.search(pattern, text):
            sla_details.append(label)
    custom_sla_requested = len(sla_details) > 0
    if custom_sla_requested:
        signals.append(f"Custom SLA clauses: {len(sla_details)}")

    # Case study / logo
    case_study_offered = bool(CASE_STUDY_RE.search(text))
    if case_study_offered:
        signals.append("Buyer open to case study / logo rights")

    # Urgency signal
    urgency_signal: str | None = None
    um = URGENCY_RE.search(text)
    if um:
        urgency_signal = um.group(0).strip()
        signals.append(f"Timeline signal: {urgency_signal}")

    return ParsedAsk(
        discount_bps=discount_bps,
        requested_discount_raw=requested_discount_raw,
        payment_terms_days=payment_terms_days,
        payment_terms_raw=payment_terms_raw,
        upfront_offered=upfront_offered,
        term_months=term_months,
        multi_year_offered=multi_year_offered,
        scope_additions=scope_additions,
        scope_addon_cost_cents=scope_addon_cost_cents,
        custom_sla_requested=custom_sla_requested,
        sla_details=sla_details,
        case_study_offered=case_study_offered,
        urgency_signal=urgency_signal,
        budget_cap_cents=budget_cap_cents,
        detected_signals=signals,
    )

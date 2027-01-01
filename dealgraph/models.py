"""Pydantic v2 contracts for dealgraph API requests, rules, economics, and deals."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .config import (
    DEFAULT_BASELINE_NET_DAYS,
    DEFAULT_COST_OF_CAPITAL_BPS,
    DEFAULT_FLOOR_MARGIN_BPS,
    DEFAULT_MAX_DISCOUNT_AUTO_BPS,
    DEFAULT_MAX_NET_DAYS_AUTO,
    MAX_BUYER_MESSAGE_LEN,
    MAX_COST_OF_CAPITAL_BPS,
    MAX_DISCOUNT_BPS,
    MAX_FLOOR_MARGIN_BPS,
    MAX_LIST_PRICE_CENTS,
    MAX_PAYMENT_DAYS,
    SUPPORTED_CURRENCIES,
)

Currency = Literal["EUR", "USD", "GBP"]
DealStatus = Literal[
    "draft",
    "awaiting_vp_approval",
    "auto_approved",
    "vp_counter_offered",
    "vp_approved",
    "rejected",
]
DecisionAction = Literal["counter_offer", "approve_exception", "reject"]
OptionId = Literal["option_a", "option_b", "option_c", "buyer_ask"]


class GiveGetRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rule_id: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9][a-z0-9_-]{1,63}$")
    trigger_type: Literal["discount", "payment_terms", "scope_addition", "sla", "case_study"]
    give_summary: str = Field(min_length=4, max_length=220)
    get_summary: str = Field(min_length=4, max_length=220)
    max_discount_bps: int = Field(ge=0, le=5000)
    target_payment_days: int = Field(ge=0, le=180)
    requires_multi_year: bool = False
    requires_logo_rights: bool = False
    enabled: bool = True


class WorkspaceRules(BaseModel):
    model_config = ConfigDict(extra="forbid")

    workspace_id: str = Field(default="default", pattern=r"^[a-z0-9][a-z0-9_-]{1,63}$")
    floor_margin_bps: int = Field(
        default=DEFAULT_FLOOR_MARGIN_BPS, ge=0, le=MAX_FLOOR_MARGIN_BPS
    )
    max_discount_auto_bps: int = Field(default=DEFAULT_MAX_DISCOUNT_AUTO_BPS, ge=0, le=5000)
    max_net_days_auto: int = Field(default=DEFAULT_MAX_NET_DAYS_AUTO, ge=0, le=180)
    baseline_net_days: int = Field(default=DEFAULT_BASELINE_NET_DAYS, ge=0, le=90)
    cost_of_capital_bps: int = Field(
        default=DEFAULT_COST_OF_CAPITAL_BPS, ge=0, le=MAX_COST_OF_CAPITAL_BPS
    )
    give_get_rules: list[GiveGetRule] = Field(default_factory=list, max_length=12)
    updated_at: str | None = None


class WorkspaceRulesUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    floor_margin_bps: int = Field(ge=0, le=MAX_FLOOR_MARGIN_BPS)
    max_discount_auto_bps: int = Field(ge=0, le=5000)
    max_net_days_auto: int = Field(ge=0, le=180)
    baseline_net_days: int = Field(ge=0, le=90)
    cost_of_capital_bps: int = Field(ge=0, le=MAX_COST_OF_CAPITAL_BPS)
    give_get_rules: list[GiveGetRule] = Field(default_factory=list, max_length=12)


class ParsedAsk(BaseModel):
    discount_bps: int = Field(default=0, ge=0, le=MAX_DISCOUNT_BPS)
    requested_discount_raw: str | None = None
    payment_terms_days: int = Field(default=DEFAULT_BASELINE_NET_DAYS, ge=0, le=MAX_PAYMENT_DAYS)
    payment_terms_raw: str | None = None
    upfront_offered: bool = False
    term_months: int = Field(default=12, ge=1, le=60)
    multi_year_offered: bool = False
    scope_additions: list[str] = Field(default_factory=list)
    scope_addon_cost_cents: int = Field(default=0, ge=0)
    custom_sla_requested: bool = False
    sla_details: list[str] = Field(default_factory=list)
    case_study_offered: bool = False
    urgency_signal: str | None = None
    budget_cap_cents: int | None = None
    detected_signals: list[str] = Field(default_factory=list)


class EconomicsSnapshot(BaseModel):
    currency: Currency
    list_price_cents: int
    direct_cost_cents: int
    scope_addon_cost_cents: int
    baseline_profit_cents: int
    baseline_margin_bps: int
    discount_bps: int
    discount_amount_cents: int
    net_price_cents: int
    payment_terms_days: int
    baseline_net_days: int
    extra_days: int
    annual_cost_of_capital_bps: int
    financing_cost_cents: int
    cashflow_saved_cents: int
    total_cost_cents: int
    effective_profit_cents: int
    effective_margin_bps: int
    profit_delta_cents: int
    profit_erosion_bps: int
    break_even_deals_bps: int | None
    floor_margin_bps: int
    below_floor: bool


class CounterOffer(BaseModel):
    option_id: Literal["option_a", "option_b", "option_c"]
    label: str
    tier: str
    recommended: bool = False
    give_summary: str
    get_summary: str
    conditions: list[str]
    discount_bps: int
    payment_terms_days: int
    term_months: int
    scope_addon_cost_cents: int
    includes_logo_rights: bool = False
    economics: EconomicsSnapshot
    profit_preserved_cents: int
    passes_floor: bool


class GateTrigger(BaseModel):
    code: Literal["margin_below_floor", "discount_above_auto", "net_days_above_auto", "scope_unpriced", "custom_sla"]
    severity: Literal["high", "medium"]
    title: str
    detail: str


class GraphTraceStep(BaseModel):
    node: str
    status: Literal["completed", "paused", "skipped"]
    duration_ms: int
    summary: str


class DealEvaluateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    client_name: str = Field(min_length=2, max_length=160)
    deal_title: str = Field(default="", max_length=200)
    currency: Currency = "EUR"
    list_price_cents: int = Field(gt=0, le=MAX_LIST_PRICE_CENTS)
    direct_cost_cents: int = Field(ge=0, le=MAX_LIST_PRICE_CENTS)
    buyer_message: str = Field(min_length=10, max_length=MAX_BUYER_MESSAGE_LEN)
    discount_override_bps: int | None = Field(default=None, ge=0, le=MAX_DISCOUNT_BPS)
    payment_days_override: int | None = Field(default=None, ge=0, le=MAX_PAYMENT_DAYS)
    scope_addon_cost_cents: int | None = Field(default=None, ge=0, le=MAX_LIST_PRICE_CENTS)
    sender_name: str = Field(default="Commercial Desk", min_length=2, max_length=80)

    @field_validator("currency")
    @classmethod
    def validate_currency(cls, value: str) -> str:
        if value not in SUPPORTED_CURRENCIES:
            raise ValueError(f"Unsupported currency: {value}")
        return value

    @field_validator("client_name", "deal_title", "buyer_message", "sender_name")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def validate_cost_below_price(self) -> DealEvaluateRequest:
        if self.direct_cost_cents >= self.list_price_cents:
            raise ValueError("direct_cost_cents must be strictly less than list_price_cents")
        return self


class DealDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: DecisionAction
    selected_option: OptionId | None = None
    approver_name: str = Field(min_length=2, max_length=120)
    approval_note: str = Field(default="", max_length=600)
    sender_name: str = Field(default="Commercial Desk", min_length=2, max_length=80)

    @field_validator("approver_name", "approval_note", "sender_name")
    @classmethod
    def strip_fields(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def validate_option_for_action(self) -> DealDecisionRequest:
        if self.action == "counter_offer" and self.selected_option not in (
            "option_a",
            "option_b",
            "option_c",
        ):
            raise ValueError("selected_option must be option_a, option_b, or option_c for counter_offer")
        return self


class DealRecord(BaseModel):
    deal_id: str
    workspace_id: str
    client_name: str
    deal_title: str
    currency: Currency
    list_price_cents: int
    direct_cost_cents: int
    floor_margin_bps: int
    baseline_net_days: int
    cost_of_capital_bps: int
    buyer_message: str
    parsed_asks: ParsedAsk
    economics: EconomicsSnapshot
    counter_offers: list[CounterOffer]
    gate_triggers: list[GateTrigger]
    status: DealStatus
    selected_option: str | None = None
    approver_name: str | None = None
    approval_note: str | None = None
    reply_subject: str | None = None
    draft_reply: str | None = None
    reply_source: Literal["deterministic", "openai", "anthropic"] = "deterministic"
    profit_preserved_cents: int = 0
    trace: list[GraphTraceStep] = Field(default_factory=list)
    created_at: str
    updated_at: str


class DealListResponse(BaseModel):
    items: list[DealRecord]
    total: int
    limit: int
    offset: int
    total_profit_preserved_cents: int
    profit_preserved_by_currency: dict[str, int] = Field(default_factory=dict)
    counts_by_status: dict[str, int]


class ScenarioPreset(BaseModel):
    id: str
    title: str
    region: str
    tag: str
    client_name: str
    deal_title: str
    currency: Currency
    list_price_cents: int
    direct_cost_cents: int
    buyer_message: str
    summary: str

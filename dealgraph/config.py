"""Configuration defaults, bounds, and environment loading."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass

SUPPORTED_CURRENCIES: tuple[str, ...] = ("EUR", "USD", "GBP")

CURRENCY_SYMBOLS: dict[str, str] = {
    "EUR": "EUR",
    "USD": "USD",
    "GBP": "GBP",
}

WORKSPACE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")
DEAL_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{4,64}$")

MAX_LIST_PRICE_CENTS = 100_000_000_000  # 1 billion major units
MAX_BUYER_MESSAGE_LEN = 4000
MAX_DISCOUNT_BPS = 9000  # 90.00%
MAX_PAYMENT_DAYS = 365
MAX_FLOOR_MARGIN_BPS = 9500  # 95.00%
MAX_COST_OF_CAPITAL_BPS = 3000  # 30.00%

DEFAULT_FLOOR_MARGIN_BPS = 3000  # 30.00%
DEFAULT_MAX_DISCOUNT_AUTO_BPS = 500  # 5.00%
DEFAULT_MAX_NET_DAYS_AUTO = 45
DEFAULT_BASELINE_NET_DAYS = 15
DEFAULT_COST_OF_CAPITAL_BPS = 800  # 8.00% annual cost of capital


@dataclass(frozen=True)
class GiveGetRuleDefault:
    rule_id: str
    trigger_type: str
    give_summary: str
    get_summary: str
    max_discount_bps: int
    target_payment_days: int
    requires_multi_year: bool = False
    requires_logo_rights: bool = False
    enabled: bool = True


DEFAULT_GIVE_GET_RULES: list[dict[str, object]] = [
    {
        "rule_id": "discount-prepay",
        "trigger_type": "discount",
        "give_summary": "Discount up to 10% off list price",
        "get_summary": "100% annual upfront payment (Net-0) and 24-month commitment",
        "max_discount_bps": 1000,
        "target_payment_days": 0,
        "requires_multi_year": True,
        "requires_logo_rights": False,
        "enabled": True,
    },
    {
        "rule_id": "net90-milestones",
        "trigger_type": "payment_terms",
        "give_summary": "Extended cashflow flexibility beyond Net-15",
        "get_summary": "Split billing: 50% at kickoff, 50% at UAT sign-off (Net-30 max)",
        "max_discount_bps": 300,
        "target_payment_days": 30,
        "requires_multi_year": False,
        "requires_logo_rights": False,
        "enabled": True,
    },
    {
        "rule_id": "scope-swap",
        "trigger_type": "scope_addition",
        "give_summary": "Preserve target net budget cap",
        "get_summary": "Defer Phase-2 add-ons or move custom integrations to a change order",
        "max_discount_bps": 0,
        "target_payment_days": 15,
        "requires_multi_year": False,
        "requires_logo_rights": False,
        "enabled": True,
    },
    {
        "rule_id": "logo-reference",
        "trigger_type": "case_study",
        "give_summary": "Additional 2.5% commercial credit",
        "get_summary": "Public logo usage and named customer case study within 90 days",
        "max_discount_bps": 250,
        "target_payment_days": 15,
        "requires_multi_year": False,
        "requires_logo_rights": True,
        "enabled": True,
    },
]


@dataclass(frozen=True)
class Settings:
    supabase_url: str
    supabase_anon_key: str
    sqlite_path: str
    default_workspace: str
    openai_api_key: str
    openai_model: str
    anthropic_api_key: str
    anthropic_model: str
    cors_origins: tuple[str, ...]
    rate_limit_max: int
    rate_limit_window_seconds: int

    @property
    def uses_supabase(self) -> bool:
        return bool(self.supabase_url and self.supabase_anon_key)

    @property
    def has_llm_key(self) -> bool:
        return bool(self.openai_api_key or self.anthropic_api_key)


def load_settings() -> Settings:
    is_vercel = bool(os.getenv("VERCEL"))
    default_sqlite = "/tmp/dealgraph.db" if is_vercel else "./dealgraph.db"
    raw_ws = (os.getenv("DEALGRAPH_DEFAULT_WORKSPACE") or "default").strip().lower()
    if not WORKSPACE_ID_RE.match(raw_ws):
        raw_ws = "default"
    raw_origins = os.getenv(
        "DEALGRAPH_CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000",
    )
    origins = tuple(o.strip() for o in raw_origins.split(",") if o.strip())
    return Settings(
        supabase_url=(os.getenv("SUPABASE_URL") or "").strip().rstrip("/"),
        supabase_anon_key=(os.getenv("SUPABASE_ANON_KEY") or "").strip(),
        sqlite_path=(os.getenv("DEALGRAPH_SQLITE_PATH") or default_sqlite).strip(),
        default_workspace=raw_ws,
        openai_api_key=(os.getenv("OPENAI_API_KEY") or "").strip(),
        openai_model=(os.getenv("OPENAI_MODEL") or "gpt-4o-mini").strip(),
        anthropic_api_key=(os.getenv("ANTHROPIC_API_KEY") or "").strip(),
        anthropic_model=(os.getenv("ANTHROPIC_MODEL") or "claude-3-5-sonnet-20241022").strip(),
        cors_origins=origins,
        rate_limit_max=max(5, min(int(os.getenv("DEALGRAPH_RATE_LIMIT_MAX", "60")), 600)),
        rate_limit_window_seconds=max(
            10, min(int(os.getenv("DEALGRAPH_RATE_LIMIT_WINDOW_SECONDS", "60")), 3600)
        ),
    )


def normalize_workspace(workspace_id: str | None, fallback: str = "default") -> str:
    candidate = (workspace_id or fallback).strip().lower()
    if WORKSPACE_ID_RE.match(candidate):
        return candidate
    return fallback

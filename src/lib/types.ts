export type Currency = "EUR" | "USD" | "GBP";

export type DealStatus =
  | "draft"
  | "awaiting_vp_approval"
  | "auto_approved"
  | "vp_counter_offered"
  | "vp_approved"
  | "rejected";

export type OptionId = "option_a" | "option_b" | "option_c";

export interface GiveGetRule {
  rule_id: string;
  trigger_type: "discount" | "payment_terms" | "scope_addition" | "sla" | "case_study";
  give_summary: string;
  get_summary: string;
  max_discount_bps: number;
  target_payment_days: number;
  requires_multi_year: boolean;
  requires_logo_rights: boolean;
  enabled: boolean;
}

export interface WorkspaceRules {
  workspace_id: string;
  floor_margin_bps: number;
  max_discount_auto_bps: number;
  max_net_days_auto: number;
  baseline_net_days: number;
  cost_of_capital_bps: number;
  give_get_rules: GiveGetRule[];
  updated_at?: string | null;
}

export interface ParsedAsk {
  discount_bps: number;
  requested_discount_raw: string | null;
  payment_terms_days: number;
  payment_terms_raw: string | null;
  upfront_offered: boolean;
  term_months: number;
  multi_year_offered: boolean;
  scope_additions: string[];
  scope_addon_cost_cents: number;
  custom_sla_requested: boolean;
  sla_details: string[];
  case_study_offered: boolean;
  urgency_signal: string | null;
  budget_cap_cents: number | null;
  detected_signals: string[];
}

export interface EconomicsSnapshot {
  currency: Currency;
  list_price_cents: number;
  direct_cost_cents: number;
  scope_addon_cost_cents: number;
  baseline_profit_cents: number;
  baseline_margin_bps: number;
  discount_bps: number;
  discount_amount_cents: number;
  net_price_cents: number;
  payment_terms_days: number;
  baseline_net_days: number;
  extra_days: number;
  annual_cost_of_capital_bps: number;
  financing_cost_cents: number;
  cashflow_saved_cents: number;
  total_cost_cents: number;
  effective_profit_cents: number;
  effective_margin_bps: number;
  profit_delta_cents: number;
  profit_erosion_bps: number;
  break_even_deals_bps: number | null;
  floor_margin_bps: number;
  below_floor: boolean;
}

export interface CounterOffer {
  option_id: OptionId;
  label: string;
  tier: string;
  recommended: boolean;
  give_summary: string;
  get_summary: string;
  conditions: string[];
  discount_bps: number;
  payment_terms_days: number;
  term_months: number;
  scope_addon_cost_cents: number;
  includes_logo_rights: boolean;
  economics: EconomicsSnapshot;
  profit_preserved_cents: number;
  passes_floor: boolean;
}

export interface GateTrigger {
  code:
    | "margin_below_floor"
    | "discount_above_auto"
    | "net_days_above_auto"
    | "scope_unpriced"
    | "custom_sla";
  severity: "high" | "medium";
  title: string;
  detail: string;
}

export interface GraphTraceStep {
  node: string;
  status: "completed" | "paused" | "skipped";
  duration_ms: number;
  summary: string;
}

export interface DealRecord {
  deal_id: string;
  workspace_id: string;
  client_name: string;
  deal_title: string;
  currency: Currency;
  list_price_cents: number;
  direct_cost_cents: number;
  floor_margin_bps: number;
  baseline_net_days: number;
  cost_of_capital_bps: number;
  buyer_message: string;
  parsed_asks: ParsedAsk;
  economics: EconomicsSnapshot;
  counter_offers: CounterOffer[];
  gate_triggers: GateTrigger[];
  status: DealStatus;
  selected_option: string | null;
  approver_name: string | null;
  approval_note: string | null;
  reply_subject: string | null;
  draft_reply: string | null;
  reply_source: "deterministic" | "openai" | "anthropic";
  profit_preserved_cents: number;
  trace: GraphTraceStep[];
  created_at: string;
  updated_at: string;
}

export interface DealListResponse {
  items: DealRecord[];
  total: number;
  limit: number;
  offset: number;
  total_profit_preserved_cents: number;
  profit_preserved_by_currency?: Record<string, number>;
  counts_by_status: Record<string, number>;
}

export interface ScenarioPreset {
  id: string;
  title: string;
  region: string;
  tag: string;
  client_name: string;
  deal_title: string;
  currency: Currency;
  list_price_cents: number;
  direct_cost_cents: number;
  buyer_message: string;
  summary: string;
}

export interface DealEvaluatePayload {
  client_name: string;
  deal_title: string;
  currency: Currency;
  list_price_cents: number;
  direct_cost_cents: number;
  buyer_message: string;
  discount_override_bps?: number | null;
  payment_days_override?: number | null;
  scope_addon_cost_cents?: number | null;
  sender_name: string;
}

export interface DealDecisionPayload {
  action: "counter_offer" | "approve_exception" | "reject";
  selected_option?: OptionId | "buyer_ask" | null;
  approver_name: string;
  approval_note: string;
  sender_name: string;
}

export interface StreamStageEvent {
  type: "stage";
  node: string;
  state: "running" | "completed" | "paused";
  duration_ms?: number;
  summary?: string;
}

"""Three realistic EU/US B2B buyer pushback scenarios."""

from __future__ import annotations

from .models import ScenarioPreset

SCENARIO_PRESETS: list[ScenarioPreset] = [
    ScenarioPreset(
        id="de-saas-net90",
        title="German SaaS -25% + Net-90",
        region="EU / DACH",
        tag="Floor Breach",
        client_name="Nordwerk Logistics GmbH",
        deal_title="Enterprise Analytics Rollout (Phase 1)",
        currency="EUR",
        list_price_cents=4_800_000,
        direct_cost_cents=2_784_000,
        buyer_message=(
            "Hi team, we reviewed your EUR 48,000 proposal with our CFO and operations lead. "
            "We like the implementation plan, however our procurement gate requires a 25% discount "
            "and Net-90 payment terms to sign this week. Let us know if you can issue an updated "
            "order form with those terms by Friday."
        ),
        summary="Margin drops from 42.0% to 21.0% after discount and Net-90 financing cost.",
    ),
    ScenarioPreset(
        id="us-scope-creep",
        title="Scope Creep for Same Price",
        region="US / Mid-Market",
        tag="Unpriced Scope",
        client_name="Harborline Health Inc.",
        deal_title="Patient Intake Automation Platform",
        currency="USD",
        list_price_cents=6_400_000,
        direct_cost_cents=3_712_000,
        buyer_message=(
            "Thanks for sending the USD 64,000 quote. The steering committee approved the budget "
            "cap at 64,000, assuming we also include SSO / SAML integration, historical data "
            "migration, and a 99.99% uptime SLA guarantee with 24/7 support at no extra fee. "
            "If included, we can target Net-60 payment terms and close end of quarter."
        ),
        summary="Unpriced SSO, migration, custom SLA, and Net-60 push margin below the 30% floor.",
    ),
    ScenarioPreset(
        id="uk-prepay-trade",
        title="Annual Prepay Trade",
        region="UK / Enterprise",
        tag="Auto / Trade",
        client_name="Thamesbridge Financial Ltd.",
        deal_title="RevOps Compliance Workspace",
        currency="GBP",
        list_price_cents=3_600_000,
        direct_cost_cents=1_872_000,
        buyer_message=(
            "Hello, we are finalizing our vendor choice for the GBP 36,000 rollout. Finance can "
            "offer 100% upfront annual payment on a 24-month commitment and approve a public case "
            "study after go-live if you can extend a 5% discount. Please confirm so we can sign."
        ),
        summary="Balanced prepay + 24-month trade stays well above the 30% floor and auto-approves.",
    ),
]

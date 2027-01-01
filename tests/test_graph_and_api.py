"""Integration tests for LangGraph HITL pause/resume and FastAPI endpoints."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from dealgraph.config import Settings
from dealgraph.server import create_app


def _make_client(tmp_path: Path, rate_limit_max: int = 60) -> TestClient:
    settings = Settings(
        supabase_url="",
        supabase_anon_key="",
        sqlite_path=str(tmp_path / "test_dealgraph.db"),
        default_workspace="default",
        openai_api_key="",
        openai_model="gpt-4o-mini",
        anthropic_api_key="",
        anthropic_model="claude-3-5-sonnet-20241022",
        cors_origins=("http://localhost:3000",),
        rate_limit_max=rate_limit_max,
        rate_limit_window_seconds=60,
    )
    return TestClient(create_app(settings))


def test_health_and_scenarios(tmp_path: Path):
    client = _make_client(tmp_path)
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["storage_backend"] == "sqlite"
    assert body["llm_mode"] == "deterministic"

    sc = client.get("/api/scenarios")
    assert sc.status_code == 200
    assert len(sc.json()) == 3


def test_hitl_vp_gate_pause_resume_and_ledger(tmp_path: Path):
    client = _make_client(tmp_path)
    payload = {
        "client_name": "Nordwerk Logistics GmbH",
        "deal_title": "Enterprise Analytics Rollout",
        "currency": "EUR",
        "list_price_cents": 4_800_000,
        "direct_cost_cents": 2_784_000,
        "buyer_message": (
            "We need a 25% discount and Net-90 payment terms to sign this week."
        ),
    }
    eval_res = client.post("/api/deals/evaluate", json=payload)
    assert eval_res.status_code == 200
    deal = eval_res.json()
    assert deal["status"] == "awaiting_vp_approval"
    assert len(deal["gate_triggers"]) >= 2
    assert len(deal["counter_offers"]) == 3
    deal_id = deal["deal_id"]

    # Resume LangGraph interrupt with Option B counter-offer
    dec_res = client.post(
        f"/api/deals/{deal_id}/decision",
        json={
            "action": "counter_offer",
            "selected_option": "option_b",
            "approver_name": "Elena Vance, VP Sales",
            "approval_note": "Approved only with annual upfront prepay.",
        },
    )
    assert dec_res.status_code == 200
    decided = dec_res.json()
    assert decided["status"] == "vp_counter_offered"
    assert decided["selected_option"] == "option_b"
    assert decided["profit_preserved_cents"] > 0
    assert "Elena Vance" in decided["draft_reply"]

    # Ledger pagination & CSV export
    listing = client.get("/api/deals?limit=10&offset=0")
    assert listing.status_code == 200
    assert listing.json()["total"] == 1
    assert listing.json()["total_profit_preserved_cents"] == decided["profit_preserved_cents"]
    assert listing.json()["profit_preserved_by_currency"]["EUR"] == decided["profit_preserved_cents"]

    # Re-deciding a finalized deal must return 409 Conflict
    dup_dec = client.post(
        f"/api/deals/{deal_id}/decision",
        json={
            "action": "reject",
            "approver_name": "Late Reviewer",
        },
    )
    assert dup_dec.status_code == 409

    csv_res = client.get("/api/deals/export.csv")
    assert csv_res.status_code == 200
    assert csv_res.headers.get("X-Export-Truncated") == "false"
    assert "Nordwerk Logistics GmbH" in csv_res.text

    memo_res = client.get(f"/api/deals/{deal_id}/memo")
    assert memo_res.status_code == 200
    assert "Deal Approval Memo" in memo_res.text

    # Workspace isolation check
    other_ws = client.get("/api/deals", headers={"X-Dealgraph-Workspace": "other-team"})
    assert other_ws.status_code == 200
    assert other_ws.json()["total"] == 0

    # Delete cleanup
    del_res = client.delete(f"/api/deals/{deal_id}")
    assert del_res.status_code == 200
    assert del_res.json()["deleted"] is True


def test_auto_approve_and_validation_errors(tmp_path: Path):
    client = _make_client(tmp_path)
    ok_res = client.post(
        "/api/deals/evaluate",
        json={
            "client_name": "Thamesbridge Financial Ltd.",
            "currency": "GBP",
            "list_price_cents": 3_600_000,
            "direct_cost_cents": 1_872_000,
            "buyer_message": "We can pay 100% upfront annual on a 24-month commitment with a 5% discount.",
        },
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["status"] == "auto_approved"

    bad_res = client.post(
        "/api/deals/evaluate",
        json={
            "client_name": "Broken Co",
            "currency": "EUR",
            "list_price_cents": 100_000,
            "direct_cost_cents": 120_000,
            "buyer_message": "Please give us a 95% discount.",
        },
    )
    assert bad_res.status_code == 422


def test_sse_stream_endpoint(tmp_path: Path):
    client = _make_client(tmp_path)
    with client.stream(
        "POST",
        "/api/deals/evaluate/stream",
        json={
            "client_name": "Stream Test GmbH",
            "currency": "EUR",
            "list_price_cents": 4_800_000,
            "direct_cost_cents": 2_784_000,
            "buyer_message": "Can you offer a 15% discount and Net-60 payment terms?",
        },
    ) as resp:
        assert resp.status_code == 200
        text = "".join(resp.iter_text())
        assert "event: stage" in text
        assert "event: result" in text
        assert "parse_asks" in text


def test_rules_update_and_rate_limit(tmp_path: Path):
    client = _make_client(tmp_path, rate_limit_max=5)
    r = client.get("/api/rules")
    assert r.status_code == 200
    rules = r.json()
    rules["floor_margin_bps"] = 3500
    update_payload = {k: v for k, v in rules.items() if k not in ("workspace_id", "updated_at")}
    put_res = client.put("/api/rules", json=update_payload)
    assert put_res.status_code == 200
    assert put_res.json()["floor_margin_bps"] == 3500

    # Exhaust remaining rate limit (already used 2 calls above)
    statuses = [client.get("/api/rules").status_code for _ in range(5)]
    assert 429 in statuses

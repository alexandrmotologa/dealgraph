"""Dual persistence layer: Supabase PostgREST (ANON_KEY + RLS) and SQLite WAL fallback."""

from __future__ import annotations

import json
import logging
import sqlite3
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from .config import (
    DEFAULT_BASELINE_NET_DAYS,
    DEFAULT_COST_OF_CAPITAL_BPS,
    DEFAULT_FLOOR_MARGIN_BPS,
    DEFAULT_GIVE_GET_RULES,
    DEFAULT_MAX_DISCOUNT_AUTO_BPS,
    DEFAULT_MAX_NET_DAYS_AUTO,
    Settings,
)
from .models import (
    CounterOffer,
    DealListResponse,
    DealRecord,
    DealStatus,
    EconomicsSnapshot,
    GateTrigger,
    GiveGetRule,
    GraphTraceStep,
    ParsedAsk,
    WorkspaceRules,
    WorkspaceRulesUpdate,
)

logger = logging.getLogger("dealgraph.storage")


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()


def default_rules(workspace_id: str) -> WorkspaceRules:
    return WorkspaceRules(
        workspace_id=workspace_id,
        floor_margin_bps=DEFAULT_FLOOR_MARGIN_BPS,
        max_discount_auto_bps=DEFAULT_MAX_DISCOUNT_AUTO_BPS,
        max_net_days_auto=DEFAULT_MAX_NET_DAYS_AUTO,
        baseline_net_days=DEFAULT_BASELINE_NET_DAYS,
        cost_of_capital_bps=DEFAULT_COST_OF_CAPITAL_BPS,
        give_get_rules=[GiveGetRule.model_validate(r) for r in DEFAULT_GIVE_GET_RULES],
        updated_at=_utc_now_iso(),
    )


def _row_to_deal(row: dict[str, Any]) -> DealRecord:
    def parse_json(value: Any, fallback: Any) -> Any:
        if isinstance(value, str):
            return json.loads(value)
        return fallback if value is None else value

    return DealRecord(
        deal_id=row["deal_id"],
        workspace_id=row["workspace_id"],
        client_name=row["client_name"],
        deal_title=row.get("deal_title") or "",
        currency=row["currency"],
        list_price_cents=int(row["list_price_cents"]),
        direct_cost_cents=int(row["direct_cost_cents"]),
        floor_margin_bps=int(row["floor_margin_bps"]),
        baseline_net_days=int(row["baseline_net_days"]),
        cost_of_capital_bps=int(row["cost_of_capital_bps"]),
        buyer_message=row["buyer_message"],
        parsed_asks=ParsedAsk.model_validate(parse_json(row.get("parsed_asks"), {})),
        economics=EconomicsSnapshot.model_validate(parse_json(row.get("economics_json"), {})),
        counter_offers=[
            CounterOffer.model_validate(o) for o in parse_json(row.get("counter_offers"), [])
        ],
        gate_triggers=[
            GateTrigger.model_validate(t) for t in parse_json(row.get("gate_triggers"), [])
        ],
        status=row["status"],
        selected_option=row.get("selected_option"),
        approver_name=row.get("approver_name"),
        approval_note=row.get("approval_note"),
        reply_subject=row.get("reply_subject"),
        draft_reply=row.get("draft_reply"),
        reply_source=row.get("reply_source") or "deterministic",
        profit_preserved_cents=int(row.get("profit_preserved_cents") or 0),
        trace=[GraphTraceStep.model_validate(s) for s in parse_json(row.get("trace_json"), [])],
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )


class DealStore:
    """Repository backed by Supabase Postgres (when configured) or SQLite WAL."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._lock = threading.Lock()
        self._sqlite_ready = False
        if not self.settings.uses_supabase:
            self._init_sqlite()

    @property
    def backend_name(self) -> str:
        return "supabase" if self.settings.uses_supabase else "sqlite"

    def _connect(self) -> sqlite3.Connection:
        db_path = Path(self.settings.sqlite_path)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        return conn

    def _init_sqlite(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS dealgraph_rules (
                        workspace_id TEXT PRIMARY KEY,
                        floor_margin_bps INTEGER NOT NULL,
                        max_discount_auto_bps INTEGER NOT NULL,
                        max_net_days_auto INTEGER NOT NULL,
                        baseline_net_days INTEGER NOT NULL,
                        cost_of_capital_bps INTEGER NOT NULL,
                        give_get_rules TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS dealgraph_deals (
                        deal_id TEXT PRIMARY KEY,
                        workspace_id TEXT NOT NULL,
                        client_name TEXT NOT NULL,
                        deal_title TEXT NOT NULL DEFAULT '',
                        currency TEXT NOT NULL,
                        list_price_cents INTEGER NOT NULL,
                        direct_cost_cents INTEGER NOT NULL,
                        floor_margin_bps INTEGER NOT NULL,
                        baseline_net_days INTEGER NOT NULL,
                        cost_of_capital_bps INTEGER NOT NULL,
                        buyer_message TEXT NOT NULL,
                        parsed_asks TEXT NOT NULL,
                        economics_json TEXT NOT NULL,
                        counter_offers TEXT NOT NULL,
                        gate_triggers TEXT NOT NULL,
                        status TEXT NOT NULL,
                        selected_option TEXT,
                        approver_name TEXT,
                        approval_note TEXT,
                        reply_subject TEXT,
                        draft_reply TEXT,
                        reply_source TEXT NOT NULL DEFAULT 'deterministic',
                        profit_preserved_cents INTEGER NOT NULL DEFAULT 0,
                        trace_json TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    );

                    CREATE INDEX IF NOT EXISTS idx_dealgraph_deals_ws_created
                        ON dealgraph_deals (workspace_id, created_at DESC);

                    CREATE INDEX IF NOT EXISTS idx_dealgraph_deals_ws_status
                        ON dealgraph_deals (workspace_id, status);

                    CREATE TABLE IF NOT EXISTS dealgraph_rate_limits (
                        bucket_key TEXT NOT NULL,
                        window_start INTEGER NOT NULL,
                        request_count INTEGER NOT NULL DEFAULT 1,
                        PRIMARY KEY (bucket_key, window_start)
                    );
                    """
                )
                conn.commit()
                # Ensure older local SQLite files receive the additive reply_source column
                cols = {r[1] for r in conn.execute("PRAGMA table_info(dealgraph_deals)").fetchall()}
                if "reply_source" not in cols:
                    conn.execute(
                        "ALTER TABLE dealgraph_deals ADD COLUMN reply_source TEXT NOT NULL DEFAULT 'deterministic'"
                    )
                    conn.commit()
                self._sqlite_ready = True
            finally:
                conn.close()

    def _ensure_sqlite(self) -> None:
        if not self._sqlite_ready:
            self._init_sqlite()

    def _sb_headers(
        self,
        *,
        workspace_id: str | None = None,
        bucket_key: str | None = None,
        prefer: str | None = None,
    ) -> dict[str, str]:
        headers = {
            "apikey": self.settings.supabase_anon_key,
            "Authorization": f"Bearer {self.settings.supabase_anon_key}",
            "Content-Type": "application/json",
        }
        if workspace_id:
            headers["x-dealgraph-workspace"] = workspace_id
        if bucket_key:
            headers["x-dealgraph-bucket"] = bucket_key
        if prefer:
            headers["Prefer"] = prefer
        return headers

    def ping(self) -> bool:
        if self.settings.uses_supabase:
            try:
                with httpx.Client(timeout=5.0) as client:
                    resp = client.get(
                        f"{self.settings.supabase_url}/rest/v1/dealgraph_rules",
                        params={"select": "workspace_id", "limit": "1"},
                        headers=self._sb_headers(workspace_id=self.settings.default_workspace),
                    )
                return resp.status_code < 400
            except Exception as exc:
                logger.warning("supabase_ping_failed", extra={"error_type": type(exc).__name__})
                return False
        try:
            self._ensure_sqlite()
            conn = self._connect()
            try:
                conn.execute("SELECT 1").fetchone()
                return True
            finally:
                conn.close()
        except Exception as exc:
            logger.warning("sqlite_ping_failed", extra={"error_type": type(exc).__name__})
            return False

    # --- Rate limiting ---
    def consume_rate_limit(
        self, bucket_key: str, window_seconds: int, max_requests: int
    ) -> tuple[bool, int, int]:
        """Returns (allowed, remaining, retry_after_seconds)."""
        if self.settings.uses_supabase:
            try:
                with httpx.Client(timeout=4.0) as client:
                    resp = client.post(
                        f"{self.settings.supabase_url}/rest/v1/rpc/dealgraph_consume_rate_limit",
                        headers=self._sb_headers(bucket_key=bucket_key),
                        json={
                            "p_bucket_key": bucket_key,
                            "p_window_seconds": window_seconds,
                            "p_max_requests": max_requests,
                        },
                    )
                if resp.status_code == 200:
                    data = resp.json()
                    row = data[0] if isinstance(data, list) and data else data
                    if isinstance(row, dict):
                        return (
                            bool(row.get("allowed", True)),
                            int(row.get("remaining", max_requests)),
                            window_seconds,
                        )
            except Exception as exc:
                logger.warning("rate_limit_fallback", extra={"error_type": type(exc).__name__})
            return True, max_requests, window_seconds

        self._ensure_sqlite()
        now_s = int(time.time())
        window_start = (now_s // window_seconds) * window_seconds
        retry_after = max(1, (window_start + window_seconds) - now_s)
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT INTO dealgraph_rate_limits (bucket_key, window_start, request_count)
                    VALUES (?, ?, 1)
                    ON CONFLICT(bucket_key, window_start)
                    DO UPDATE SET request_count = request_count + 1
                    """,
                    (bucket_key, window_start),
                )
                row = conn.execute(
                    "SELECT request_count FROM dealgraph_rate_limits WHERE bucket_key = ? AND window_start = ?",
                    (bucket_key, window_start),
                ).fetchone()
                # Opportunistic cleanup of expired windows
                conn.execute(
                    "DELETE FROM dealgraph_rate_limits WHERE window_start < ?",
                    (window_start - window_seconds * 4,),
                )
                conn.commit()
                count = int(row["request_count"]) if row else 1
                return count <= max_requests, max(0, max_requests - count), retry_after
            finally:
                conn.close()

    # --- Rules ---
    def get_rules(self, workspace_id: str) -> WorkspaceRules:
        if self.settings.uses_supabase:
            with httpx.Client(timeout=6.0) as client:
                resp = client.get(
                    f"{self.settings.supabase_url}/rest/v1/dealgraph_rules",
                    params={"workspace_id": f"eq.{workspace_id}", "limit": "1"},
                    headers=self._sb_headers(workspace_id=workspace_id),
                )
                resp.raise_for_status()
                rows = resp.json()
            if rows:
                r = rows[0]
                return WorkspaceRules(
                    workspace_id=r["workspace_id"],
                    floor_margin_bps=int(r["floor_margin_bps"]),
                    max_discount_auto_bps=int(r["max_discount_auto_bps"]),
                    max_net_days_auto=int(r["max_net_days_auto"]),
                    baseline_net_days=int(r["baseline_net_days"]),
                    cost_of_capital_bps=int(r["cost_of_capital_bps"]),
                    give_get_rules=[GiveGetRule.model_validate(g) for g in (r.get("give_get_rules") or [])],
                    updated_at=str(r.get("updated_at") or _utc_now_iso()),
                )
            return default_rules(workspace_id)

        self._ensure_sqlite()
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT * FROM dealgraph_rules WHERE workspace_id = ?",
                (workspace_id,),
            ).fetchone()
            if not row:
                return default_rules(workspace_id)
            return WorkspaceRules(
                workspace_id=row["workspace_id"],
                floor_margin_bps=int(row["floor_margin_bps"]),
                max_discount_auto_bps=int(row["max_discount_auto_bps"]),
                max_net_days_auto=int(row["max_net_days_auto"]),
                baseline_net_days=int(row["baseline_net_days"]),
                cost_of_capital_bps=int(row["cost_of_capital_bps"]),
                give_get_rules=[
                    GiveGetRule.model_validate(g) for g in json.loads(row["give_get_rules"])
                ],
                updated_at=row["updated_at"],
            )
        finally:
            conn.close()

    def save_rules(self, workspace_id: str, payload: WorkspaceRulesUpdate) -> WorkspaceRules:
        now_iso = _utc_now_iso()
        rules_json = [g.model_dump() for g in payload.give_get_rules]
        record = {
            "workspace_id": workspace_id,
            "floor_margin_bps": payload.floor_margin_bps,
            "max_discount_auto_bps": payload.max_discount_auto_bps,
            "max_net_days_auto": payload.max_net_days_auto,
            "baseline_net_days": payload.baseline_net_days,
            "cost_of_capital_bps": payload.cost_of_capital_bps,
            "give_get_rules": rules_json,
            "updated_at": now_iso,
        }
        if self.settings.uses_supabase:
            with httpx.Client(timeout=6.0) as client:
                resp = client.post(
                    f"{self.settings.supabase_url}/rest/v1/dealgraph_rules",
                    params={"on_conflict": "workspace_id"},
                    headers=self._sb_headers(
                        workspace_id=workspace_id,
                        prefer="resolution=merge-duplicates,return=representation",
                    ),
                    json=record,
                )
                resp.raise_for_status()
            return WorkspaceRules.model_validate(record)

        self._ensure_sqlite()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT INTO dealgraph_rules (
                        workspace_id, floor_margin_bps, max_discount_auto_bps,
                        max_net_days_auto, baseline_net_days, cost_of_capital_bps,
                        give_get_rules, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(workspace_id) DO UPDATE SET
                        floor_margin_bps = excluded.floor_margin_bps,
                        max_discount_auto_bps = excluded.max_discount_auto_bps,
                        max_net_days_auto = excluded.max_net_days_auto,
                        baseline_net_days = excluded.baseline_net_days,
                        cost_of_capital_bps = excluded.cost_of_capital_bps,
                        give_get_rules = excluded.give_get_rules,
                        updated_at = excluded.updated_at
                    """,
                    (
                        workspace_id,
                        payload.floor_margin_bps,
                        payload.max_discount_auto_bps,
                        payload.max_net_days_auto,
                        payload.baseline_net_days,
                        payload.cost_of_capital_bps,
                        json.dumps(rules_json),
                        now_iso,
                    ),
                )
                conn.commit()
            finally:
                conn.close()
        return WorkspaceRules.model_validate(record)

    # --- Deals ---
    def save_deal(self, deal: DealRecord) -> DealRecord:
        payload = {
            "deal_id": deal.deal_id,
            "workspace_id": deal.workspace_id,
            "client_name": deal.client_name,
            "deal_title": deal.deal_title,
            "currency": deal.currency,
            "list_price_cents": deal.list_price_cents,
            "direct_cost_cents": deal.direct_cost_cents,
            "floor_margin_bps": deal.floor_margin_bps,
            "baseline_net_days": deal.baseline_net_days,
            "cost_of_capital_bps": deal.cost_of_capital_bps,
            "buyer_message": deal.buyer_message,
            "parsed_asks": deal.parsed_asks.model_dump(),
            "economics_json": deal.economics.model_dump(),
            "counter_offers": [o.model_dump() for o in deal.counter_offers],
            "gate_triggers": [t.model_dump() for t in deal.gate_triggers],
            "status": deal.status,
            "selected_option": deal.selected_option,
            "approver_name": deal.approver_name,
            "approval_note": deal.approval_note,
            "reply_subject": deal.reply_subject,
            "draft_reply": deal.draft_reply,
            "reply_source": deal.reply_source,
            "profit_preserved_cents": deal.profit_preserved_cents,
            "trace_json": [s.model_dump() for s in deal.trace],
            "created_at": deal.created_at,
            "updated_at": deal.updated_at,
        }
        if self.settings.uses_supabase:
            with httpx.Client(timeout=8.0) as client:
                resp = client.post(
                    f"{self.settings.supabase_url}/rest/v1/dealgraph_deals",
                    params={"on_conflict": "deal_id"},
                    headers=self._sb_headers(
                        workspace_id=deal.workspace_id,
                        prefer="resolution=merge-duplicates,return=representation",
                    ),
                    json=payload,
                )
                resp.raise_for_status()
            return deal

        self._ensure_sqlite()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT INTO dealgraph_deals (
                        deal_id, workspace_id, client_name, deal_title, currency,
                        list_price_cents, direct_cost_cents, floor_margin_bps,
                        baseline_net_days, cost_of_capital_bps, buyer_message,
                        parsed_asks, economics_json, counter_offers, gate_triggers,
                        status, selected_option, approver_name, approval_note,
                        reply_subject, draft_reply, reply_source, profit_preserved_cents,
                        trace_json, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(deal_id) DO UPDATE SET
                        status = excluded.status,
                        selected_option = excluded.selected_option,
                        approver_name = excluded.approver_name,
                        approval_note = excluded.approval_note,
                        reply_subject = excluded.reply_subject,
                        draft_reply = excluded.draft_reply,
                        reply_source = excluded.reply_source,
                        profit_preserved_cents = excluded.profit_preserved_cents,
                        trace_json = excluded.trace_json,
                        updated_at = excluded.updated_at
                    """,
                    (
                        deal.deal_id,
                        deal.workspace_id,
                        deal.client_name,
                        deal.deal_title,
                        deal.currency,
                        deal.list_price_cents,
                        deal.direct_cost_cents,
                        deal.floor_margin_bps,
                        deal.baseline_net_days,
                        deal.cost_of_capital_bps,
                        deal.buyer_message,
                        json.dumps(payload["parsed_asks"]),
                        json.dumps(payload["economics_json"]),
                        json.dumps(payload["counter_offers"]),
                        json.dumps(payload["gate_triggers"]),
                        deal.status,
                        deal.selected_option,
                        deal.approver_name,
                        deal.approval_note,
                        deal.reply_subject,
                        deal.draft_reply,
                        deal.reply_source,
                        deal.profit_preserved_cents,
                        json.dumps(payload["trace_json"]),
                        deal.created_at,
                        deal.updated_at,
                    ),
                )
                conn.commit()
            finally:
                conn.close()
        return deal

    def get_deal(self, workspace_id: str, deal_id: str) -> DealRecord | None:
        if self.settings.uses_supabase:
            with httpx.Client(timeout=6.0) as client:
                resp = client.get(
                    f"{self.settings.supabase_url}/rest/v1/dealgraph_deals",
                    params={
                        "workspace_id": f"eq.{workspace_id}",
                        "deal_id": f"eq.{deal_id}",
                        "limit": "1",
                    },
                    headers=self._sb_headers(workspace_id=workspace_id),
                )
                resp.raise_for_status()
                rows = resp.json()
            return _row_to_deal(rows[0]) if rows else None

        self._ensure_sqlite()
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT * FROM dealgraph_deals WHERE workspace_id = ? AND deal_id = ?",
                (workspace_id, deal_id),
            ).fetchone()
            return _row_to_deal(dict(row)) if row else None
        finally:
            conn.close()

    def list_deals(
        self,
        workspace_id: str,
        *,
        limit: int = 25,
        offset: int = 0,
        status: DealStatus | None = None,
    ) -> DealListResponse:
        safe_limit = max(1, min(limit, 100))
        safe_offset = max(0, offset)

        if self.settings.uses_supabase:
            params: dict[str, str] = {
                "workspace_id": f"eq.{workspace_id}",
                "order": "created_at.desc",
                "limit": str(safe_limit),
                "offset": str(safe_offset),
            }
            if status:
                params["status"] = f"eq.{status}"

            with httpx.Client(timeout=8.0) as client:
                resp = client.get(
                    f"{self.settings.supabase_url}/rest/v1/dealgraph_deals",
                    params=params,
                    headers=self._sb_headers(workspace_id=workspace_id, prefer="count=exact"),
                )
                resp.raise_for_status()
                rows = resp.json()
                content_range = resp.headers.get("Content-Range", "")
                total = len(rows)
                if "/" in content_range:
                    tail = content_range.split("/")[-1]
                    if tail.isdigit():
                        total = int(tail)

                summary_resp = client.get(
                    f"{self.settings.supabase_url}/rest/v1/dealgraph_deals",
                    params={
                        "workspace_id": f"eq.{workspace_id}",
                        "select": "status,currency,profit_preserved_cents",
                        "limit": "1000",
                    },
                    headers=self._sb_headers(workspace_id=workspace_id),
                )
                summary_rows = summary_resp.json() if summary_resp.status_code == 200 else []

            counts: dict[str, int] = {}
            by_currency: dict[str, int] = {}
            total_preserved = 0
            for sr in summary_rows:
                st = str(sr.get("status") or "")
                cur = str(sr.get("currency") or "EUR")
                saved_cents = int(sr.get("profit_preserved_cents") or 0)
                counts[st] = counts.get(st, 0) + 1
                total_preserved += saved_cents
                if saved_cents != 0:
                    by_currency[cur] = by_currency.get(cur, 0) + saved_cents

            return DealListResponse(
                items=[_row_to_deal(r) for r in rows],
                total=total,
                limit=safe_limit,
                offset=safe_offset,
                total_profit_preserved_cents=total_preserved,
                profit_preserved_by_currency=by_currency,
                counts_by_status=counts,
            )

        self._ensure_sqlite()
        conn = self._connect()
        try:
            where = "WHERE workspace_id = ?"
            args: list[Any] = [workspace_id]
            if status:
                where += " AND status = ?"
                args.append(status)

            total_row = conn.execute(
                f"SELECT COUNT(*) AS c FROM dealgraph_deals {where}",
                args,
            ).fetchone()
            total = int(total_row["c"]) if total_row else 0

            rows = conn.execute(
                f"SELECT * FROM dealgraph_deals {where} ORDER BY created_at DESC LIMIT ? OFFSET ?",
                [*args, safe_limit, safe_offset],
            ).fetchall()

            agg_rows = conn.execute(
                "SELECT status, COUNT(*) AS c, SUM(profit_preserved_cents) AS saved FROM dealgraph_deals WHERE workspace_id = ? GROUP BY status",
                (workspace_id,),
            ).fetchall()
            counts = {}
            total_preserved = 0
            for ar in agg_rows:
                counts[str(ar["status"])] = int(ar["c"])
                total_preserved += int(ar["saved"] or 0)

            cur_rows = conn.execute(
                "SELECT currency, SUM(profit_preserved_cents) AS saved FROM dealgraph_deals WHERE workspace_id = ? GROUP BY currency",
                (workspace_id,),
            ).fetchall()
            by_currency = {
                str(cr["currency"]): int(cr["saved"] or 0)
                for cr in cur_rows
                if int(cr["saved"] or 0) != 0
            }

            return DealListResponse(
                items=[_row_to_deal(dict(r)) for r in rows],
                total=total,
                limit=safe_limit,
                offset=safe_offset,
                total_profit_preserved_cents=total_preserved,
                profit_preserved_by_currency=by_currency,
                counts_by_status=counts,
            )
        finally:
            conn.close()

    def delete_deal(self, workspace_id: str, deal_id: str) -> bool:
        if self.settings.uses_supabase:
            with httpx.Client(timeout=6.0) as client:
                resp = client.delete(
                    f"{self.settings.supabase_url}/rest/v1/dealgraph_deals",
                    params={
                        "workspace_id": f"eq.{workspace_id}",
                        "deal_id": f"eq.{deal_id}",
                    },
                    headers=self._sb_headers(
                        workspace_id=workspace_id,
                        prefer="return=representation",
                    ),
                )
                resp.raise_for_status()
                return len(resp.json()) > 0

        self._ensure_sqlite()
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(
                    "DELETE FROM dealgraph_deals WHERE workspace_id = ? AND deal_id = ?",
                    (workspace_id, deal_id),
                )
                conn.commit()
                return cur.rowcount > 0
            finally:
                conn.close()

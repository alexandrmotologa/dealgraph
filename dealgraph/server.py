"""FastAPI REST + Server-Sent Events server for dealgraph."""

from __future__ import annotations

import asyncio
import json
import logging
import secrets
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from threading import Thread
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse

from .config import (
    DEAL_ID_RE,
    WORKSPACE_ID_RE,
    Settings,
    load_settings,
    normalize_workspace,
)
from .exporters import build_deal_memo_markdown, export_deals_csv
from .graph import DealEngine
from .models import (
    CounterOffer,
    DealDecisionRequest,
    DealEvaluateRequest,
    DealListResponse,
    DealRecord,
    DealStatus,
    EconomicsSnapshot,
    GateTrigger,
    GraphTraceStep,
    ParsedAsk,
    ScenarioPreset,
    WorkspaceRules,
    WorkspaceRulesUpdate,
)
from .seed import SCENARIO_PRESETS
from .storage import DealStore

logging.basicConfig(
    level=logging.INFO,
    format='{"ts":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","msg":"%(message)s"}',
)
logger = logging.getLogger("dealgraph.api")


def _new_deal_id() -> str:
    return f"dg_{secrets.token_hex(6)}"


def _resolve_workspace(
    x_dealgraph_workspace: str | None = Header(default=None),
    workspace_id: str | None = Query(default=None),
) -> str:
    settings = load_settings()
    raw = (x_dealgraph_workspace or workspace_id or settings.default_workspace).strip().lower()
    if raw and not WORKSPACE_ID_RE.match(raw):
        raise HTTPException(
            status_code=422,
            detail="Invalid workspace identifier. Use 2-64 lowercase alphanumeric characters, hyphens, or underscores.",
        )
    return normalize_workspace(raw, settings.default_workspace)


def _validate_deal_id(deal_id: str) -> str:
    if not DEAL_ID_RE.match(deal_id):
        raise HTTPException(status_code=422, detail="Invalid deal identifier format.")
    return deal_id


def create_app(settings: Settings | None = None) -> FastAPI:
    active_settings = settings or load_settings()
    store = DealStore(active_settings)
    engine = DealEngine(active_settings)

    app = FastAPI(
        title="dealgraph API",
        version="0.1.0",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(active_settings.cors_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-Dealgraph-Workspace"],
    )

    @app.middleware("http")
    async def security_and_rate_limit(request: Request, call_next):
        if request.url.path.startswith("/api/") and request.url.path != "/api/health":
            client_ip = (
                request.headers.get("x-forwarded-for", "").split(",")[0].strip()
                or (request.client.host if request.client else "local")
            )
            ws = (request.headers.get("x-dealgraph-workspace") or active_settings.default_workspace).strip().lower()
            if not WORKSPACE_ID_RE.match(ws):
                ws = "invalid"
            bucket = f"dg:{ws}:{client_ip[:64]}"
            allowed, remaining, retry_after = store.consume_rate_limit(
                bucket,
                active_settings.rate_limit_window_seconds,
                active_settings.rate_limit_max,
            )
            if not allowed:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Rate limit exceeded. Please retry shortly."},
                    headers={"Retry-After": str(retry_after), "X-RateLimit-Remaining": "0"},
                )
            response = await call_next(request)
            response.headers["X-RateLimit-Remaining"] = str(remaining)
        else:
            response = await call_next(request)

        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(_request: Request, exc: RequestValidationError):
        clean_errors = [
            {
                "field": ".".join(str(loc) for loc in err.get("loc", []) if loc != "body"),
                "message": err.get("msg", "Invalid input"),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content={"detail": "Validation failed", "errors": clean_errors},
        )

    @app.exception_handler(ValueError)
    async def value_error_handler(_request: Request, exc: ValueError):
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(Exception)
    async def unhandled_error_handler(_request: Request, exc: Exception):
        logger.error("unhandled_api_error", extra={"error_type": type(exc).__name__})
        return JSONResponse(
            status_code=500,
            content={"detail": "An internal error occurred while processing the deal request."},
        )

    def _persist_evaluated_deal(
        *,
        deal_id: str,
        workspace_id: str,
        payload: DealEvaluateRequest,
        rules: WorkspaceRules,
        result: dict[str, Any],
    ) -> DealRecord:
        now_iso = datetime.now(UTC).isoformat()
        record = DealRecord(
            deal_id=deal_id,
            workspace_id=workspace_id,
            client_name=payload.client_name,
            deal_title=payload.deal_title or f"{payload.client_name} Proposal",
            currency=payload.currency,
            list_price_cents=payload.list_price_cents,
            direct_cost_cents=payload.direct_cost_cents,
            floor_margin_bps=rules.floor_margin_bps,
            baseline_net_days=rules.baseline_net_days,
            cost_of_capital_bps=rules.cost_of_capital_bps,
            buyer_message=payload.buyer_message,
            parsed_asks=ParsedAsk.model_validate(result["parsed_asks"]),
            economics=EconomicsSnapshot.model_validate(result["economics"]),
            counter_offers=[CounterOffer.model_validate(o) for o in result["counter_offers"]],
            gate_triggers=[GateTrigger.model_validate(t) for t in result["gate_triggers"]],
            status=result["status"],
            selected_option=result.get("selected_option"),
            approver_name=result.get("approver_name"),
            approval_note=result.get("approval_note"),
            reply_subject=result.get("reply_subject"),
            draft_reply=result.get("draft_reply"),
            reply_source=result.get("reply_source", "deterministic"),
            profit_preserved_cents=int(result.get("profit_preserved_cents") or 0),
            trace=[GraphTraceStep.model_validate(s) for s in result.get("trace", [])],
            created_at=now_iso,
            updated_at=now_iso,
        )
        return store.save_deal(record)

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        db_ok = store.ping()
        return {
            "status": "ok" if db_ok else "degraded",
            "service": "dealgraph",
            "version": "0.1.0",
            "storage_backend": store.backend_name,
            "storage_ok": db_ok,
            "llm_mode": "enhanced" if active_settings.has_llm_key else "deterministic",
        }

    @app.get("/api/scenarios", response_model=list[ScenarioPreset])
    def list_scenarios() -> list[ScenarioPreset]:
        return SCENARIO_PRESETS

    @app.get("/api/rules", response_model=WorkspaceRules)
    def get_rules(workspace_id: str = Depends(_resolve_workspace)) -> WorkspaceRules:
        return store.get_rules(workspace_id)

    @app.put("/api/rules", response_model=WorkspaceRules)
    def update_rules(
        payload: WorkspaceRulesUpdate,
        workspace_id: str = Depends(_resolve_workspace),
    ) -> WorkspaceRules:
        return store.save_rules(workspace_id, payload)

    @app.post("/api/deals/evaluate", response_model=DealRecord)
    def evaluate_deal(
        payload: DealEvaluateRequest,
        workspace_id: str = Depends(_resolve_workspace),
    ) -> DealRecord:
        rules = store.get_rules(workspace_id)
        deal_id = _new_deal_id()
        result = engine.evaluate(
            deal_id=deal_id,
            workspace_id=workspace_id,
            request=payload,
            rules=rules,
        )
        record = _persist_evaluated_deal(
            deal_id=deal_id,
            workspace_id=workspace_id,
            payload=payload,
            rules=rules,
            result=result,
        )
        logger.info(
            "deal_evaluated",
            extra={
                "deal_id": record.deal_id,
                "workspace": workspace_id,
                "status": record.status,
                "triggers": len(record.gate_triggers),
            },
        )
        return record

    @app.post("/api/deals/evaluate/stream")
    async def evaluate_deal_stream(
        payload: DealEvaluateRequest,
        workspace_id: str = Depends(_resolve_workspace),
    ) -> StreamingResponse:
        rules = store.get_rules(workspace_id)
        deal_id = _new_deal_id()
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()

        def emit_threadsafe(event: dict[str, Any] | None) -> None:
            loop.call_soon_threadsafe(queue.put_nowait, event)

        def worker() -> None:
            try:
                result = engine.evaluate(
                    deal_id=deal_id,
                    workspace_id=workspace_id,
                    request=payload,
                    rules=rules,
                    event_hook=emit_threadsafe,
                )
                record = _persist_evaluated_deal(
                    deal_id=deal_id,
                    workspace_id=workspace_id,
                    payload=payload,
                    rules=rules,
                    result=result,
                )
                emit_threadsafe({"type": "result", "deal": record.model_dump()})
            except Exception as exc:
                logger.error("deal_stream_error", extra={"error_type": type(exc).__name__})
                emit_threadsafe(
                    {
                        "type": "error",
                        "message": "Failed to evaluate buyer email. Check input bounds and retry.",
                    }
                )
            finally:
                emit_threadsafe(None)

        Thread(target=worker, daemon=True).start()

        async def event_generator() -> AsyncIterator[str]:
            while True:
                event = await queue.get()
                if event is None:
                    break
                event_name = event.get("type", "stage")
                yield f"event: {event_name}\ndata: {json.dumps(event)}\n\n"

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache, no-transform",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    @app.post("/api/deals/{deal_id}/decision", response_model=DealRecord)
    def submit_decision(
        deal_id: str,
        payload: DealDecisionRequest,
        workspace_id: str = Depends(_resolve_workspace),
    ) -> DealRecord:
        valid_id = _validate_deal_id(deal_id)
        existing = store.get_deal(workspace_id, valid_id)
        if not existing:
            raise HTTPException(status_code=404, detail="Deal not found in this workspace.")
        if existing.status != "awaiting_vp_approval":
            raise HTTPException(
                status_code=409,
                detail="Deal is already finalized and not awaiting VP approval.",
            )

        resumed = engine.resume_decision(
            deal_id=existing.deal_id,
            client_name=existing.client_name,
            deal_title=existing.deal_title,
            currency=existing.currency,
            buyer_economics=existing.economics,
            asks=existing.parsed_asks,
            counter_offers=existing.counter_offers,
            gate_triggers=existing.gate_triggers,
            prior_trace=existing.trace,
            decision=payload,
        )
        updated = existing.model_copy(
            update={
                "status": resumed["status"],
                "selected_option": resumed.get("selected_option"),
                "approver_name": resumed.get("approver_name"),
                "approval_note": resumed.get("approval_note"),
                "profit_preserved_cents": int(resumed.get("profit_preserved_cents") or 0),
                "reply_subject": resumed.get("reply_subject"),
                "draft_reply": resumed.get("draft_reply"),
                "reply_source": resumed.get("reply_source", "deterministic"),
                "trace": [GraphTraceStep.model_validate(s) for s in resumed.get("trace", [])],
                "updated_at": datetime.now(UTC).isoformat(),
            }
        )
        saved = store.save_deal(updated)
        logger.info(
            "deal_decision_saved",
            extra={
                "deal_id": saved.deal_id,
                "workspace": workspace_id,
                "status": saved.status,
                "selected_option": saved.selected_option or "none",
            },
        )
        return saved

    @app.get("/api/deals", response_model=DealListResponse)
    def list_deals(
        limit: int = Query(default=25, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        status: DealStatus | None = Query(default=None),
        workspace_id: str = Depends(_resolve_workspace),
    ) -> DealListResponse:
        return store.list_deals(workspace_id, limit=limit, offset=offset, status=status)

    @app.get("/api/deals/export.csv")
    def export_csv(
        status: DealStatus | None = Query(default=None),
        workspace_id: str = Depends(_resolve_workspace),
    ) -> Response:
        max_rows = 1000
        page_size = 100
        collected: list[DealRecord] = []
        offset = 0
        total = 0
        while offset < max_rows:
            listing = store.list_deals(workspace_id, limit=page_size, offset=offset, status=status)
            total = listing.total
            if not listing.items:
                break
            collected.extend(listing.items)
            offset += len(listing.items)
            if offset >= total or len(listing.items) < page_size:
                break
        truncated = total > len(collected)
        content = export_deals_csv(collected)
        return Response(
            content=content,
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="dealgraph-ledger.csv"',
                "X-Content-Type-Options": "nosniff",
                "X-Export-Truncated": "true" if truncated else "false",
                "X-Export-Row-Count": str(len(collected)),
            },
        )

    @app.get("/api/deals/{deal_id}", response_model=DealRecord)
    def get_deal(
        deal_id: str,
        workspace_id: str = Depends(_resolve_workspace),
    ) -> DealRecord:
        valid_id = _validate_deal_id(deal_id)
        record = store.get_deal(workspace_id, valid_id)
        if not record:
            raise HTTPException(status_code=404, detail="Deal not found in this workspace.")
        return record

    @app.get("/api/deals/{deal_id}/memo")
    def get_deal_memo(
        deal_id: str,
        workspace_id: str = Depends(_resolve_workspace),
    ) -> PlainTextResponse:
        valid_id = _validate_deal_id(deal_id)
        record = store.get_deal(workspace_id, valid_id)
        if not record:
            raise HTTPException(status_code=404, detail="Deal not found in this workspace.")
        return PlainTextResponse(
            content=build_deal_memo_markdown(record),
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{valid_id}-memo.md"'},
        )

    @app.delete("/api/deals/{deal_id}")
    def delete_deal(
        deal_id: str,
        workspace_id: str = Depends(_resolve_workspace),
    ) -> dict[str, Any]:
        valid_id = _validate_deal_id(deal_id)
        deleted = store.delete_deal(workspace_id, valid_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Deal not found in this workspace.")
        return {"deleted": True, "deal_id": valid_id}

    return app


app = create_app()

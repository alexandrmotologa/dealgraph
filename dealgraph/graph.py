"""LangGraph StateGraph pipeline with HITL interrupt() VP Approval Gate."""

from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable
from typing import Any, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from .config import Settings
from .economics import compute_economics, format_bps, format_money_plain
from .models import (
    CounterOffer,
    Currency,
    DealDecisionRequest,
    DealEvaluateRequest,
    DealStatus,
    EconomicsSnapshot,
    GateTrigger,
    GraphTraceStep,
    ParsedAsk,
    WorkspaceRules,
)
from .parser import parse_buyer_message
from .playbook import evaluate_policy_gate, generate_give_get_offers
from .reply import ReplySource, build_deterministic_reply, maybe_refine_reply_with_llm


class DealGraphState(TypedDict, total=False):
    deal_id: str
    workspace_id: str
    request: dict[str, Any]
    rules: dict[str, Any]
    parsed_asks: dict[str, Any]
    economics: dict[str, Any]
    counter_offers: list[dict[str, Any]]
    gate_triggers: list[dict[str, Any]]
    requires_vp_gate: bool
    decision: dict[str, Any] | None
    status: DealStatus
    selected_option: str | None
    approver_name: str | None
    approval_note: str | None
    profit_preserved_cents: int
    reply_subject: str | None
    draft_reply: str | None
    reply_source: ReplySource
    trace: list[dict[str, Any]]


def _elapsed_ms(start: float) -> int:
    return max(0, int((time.perf_counter() - start) * 1000))


def _append_trace(
    state: DealGraphState,
    node: str,
    status: str,
    duration_ms: int,
    summary: str,
) -> list[dict[str, Any]]:
    current = list(state.get("trace") or [])
    current.append(
        GraphTraceStep(
            node=node,
            status=status,  # type: ignore[arg-type]
            duration_ms=duration_ms,
            summary=summary,
        ).model_dump()
    )
    return current


def build_deal_graph(
    settings: Settings,
    *,
    checkpointer: MemorySaver | None = None,
    event_hook: Callable[[dict[str, Any]], None] | None = None,
):
    """Compile the dealgraph LangGraph workflow with HITL VP approval interrupt()."""

    def emit(event_type: str, payload: dict[str, Any]) -> None:
        if event_hook:
            event_hook({"type": event_type, **payload})

    def node_parse_asks(state: DealGraphState) -> dict[str, Any]:
        t0 = time.perf_counter()
        req = DealEvaluateRequest.model_validate(state["request"])
        rules = WorkspaceRules.model_validate(state["rules"])
        emit("stage", {"node": "parse_asks", "state": "running"})

        asks = parse_buyer_message(
            req.buyer_message,
            baseline_net_days=rules.baseline_net_days,
            list_price_cents=req.list_price_cents,
            discount_override_bps=req.discount_override_bps,
            payment_days_override=req.payment_days_override,
            scope_addon_cost_override_cents=req.scope_addon_cost_cents,
        )
        summary = (
            f"Discount {format_bps(asks.discount_bps)}, Net-{asks.payment_terms_days}"
            + (f", {len(asks.scope_additions)} scope ask(s)" if asks.scope_additions else "")
            + (", custom SLA" if asks.custom_sla_requested else "")
        )
        ms = _elapsed_ms(t0)
        emit("stage", {"node": "parse_asks", "state": "completed", "duration_ms": ms, "summary": summary})
        return {
            "parsed_asks": asks.model_dump(),
            "trace": _append_trace(state, "parse_asks", "completed", ms, summary),
        }

    def node_compute_economics(state: DealGraphState) -> dict[str, Any]:
        t0 = time.perf_counter()
        req = DealEvaluateRequest.model_validate(state["request"])
        rules = WorkspaceRules.model_validate(state["rules"])
        asks = ParsedAsk.model_validate(state["parsed_asks"])
        emit("stage", {"node": "compute_economics", "state": "running"})

        econ = compute_economics(
            currency=req.currency,
            list_price_cents=req.list_price_cents,
            direct_cost_cents=req.direct_cost_cents,
            discount_bps=asks.discount_bps,
            payment_terms_days=asks.payment_terms_days,
            baseline_net_days=rules.baseline_net_days,
            annual_cost_of_capital_bps=rules.cost_of_capital_bps,
            floor_margin_bps=rules.floor_margin_bps,
            scope_addon_cost_cents=asks.scope_addon_cost_cents,
        )
        summary = (
            f"Margin {format_bps(econ.baseline_margin_bps)} -> {format_bps(econ.effective_margin_bps)}, "
            f"financing cost {format_money_plain(econ.financing_cost_cents, econ.currency)}"
        )
        ms = _elapsed_ms(t0)
        emit(
            "stage",
            {"node": "compute_economics", "state": "completed", "duration_ms": ms, "summary": summary},
        )
        return {
            "economics": econ.model_dump(),
            "trace": _append_trace(state, "compute_economics", "completed", ms, summary),
        }

    def node_select_give_gets(state: DealGraphState) -> dict[str, Any]:
        t0 = time.perf_counter()
        req = DealEvaluateRequest.model_validate(state["request"])
        rules = WorkspaceRules.model_validate(state["rules"])
        asks = ParsedAsk.model_validate(state["parsed_asks"])
        econ = EconomicsSnapshot.model_validate(state["economics"])
        emit("stage", {"node": "select_give_gets", "state": "running"})

        offers = generate_give_get_offers(
            currency=req.currency,
            list_price_cents=req.list_price_cents,
            direct_cost_cents=req.direct_cost_cents,
            asks=asks,
            buyer_economics=econ,
            rules=rules,
        )
        best_preserved = max((o.profit_preserved_cents for o in offers), default=0)
        summary = (
            f"3 Give-Get options prepared (best margin recovery "
            f"{format_money_plain(best_preserved, req.currency)})"
        )
        ms = _elapsed_ms(t0)
        emit(
            "stage",
            {"node": "select_give_gets", "state": "completed", "duration_ms": ms, "summary": summary},
        )
        return {
            "counter_offers": [o.model_dump() for o in offers],
            "trace": _append_trace(state, "select_give_gets", "completed", ms, summary),
        }

    def node_policy_floor_gate(state: DealGraphState) -> dict[str, Any]:
        t0 = time.perf_counter()
        rules = WorkspaceRules.model_validate(state["rules"])
        asks = ParsedAsk.model_validate(state["parsed_asks"])
        econ = EconomicsSnapshot.model_validate(state["economics"])
        emit("stage", {"node": "policy_floor_gate", "state": "running"})

        triggers = evaluate_policy_gate(economics=econ, asks=asks, rules=rules)
        requires_gate = len(triggers) > 0
        summary = (
            f"VP HITL gate triggered ({len(triggers)} rule(s))"
            if requires_gate
            else "Within policy guardrails (auto-approve eligible)"
        )
        ms = _elapsed_ms(t0)
        emit(
            "stage",
            {
                "node": "policy_floor_gate",
                "state": "paused" if requires_gate else "completed",
                "duration_ms": ms,
                "summary": summary,
            },
        )
        return {
            "gate_triggers": [t.model_dump() for t in triggers],
            "requires_vp_gate": requires_gate,
            "status": "awaiting_vp_approval" if requires_gate else "auto_approved",
            "trace": _append_trace(
                state,
                "policy_floor_gate",
                "paused" if requires_gate else "completed",
                ms,
                summary,
            ),
        }

    def route_after_gate(state: DealGraphState) -> str:
        return "vp_approval_gate" if state.get("requires_vp_gate") else "draft_reply"

    def node_vp_approval_gate(state: DealGraphState) -> dict[str, Any]:
        # Real LangGraph interrupt() pauses execution until a VP decision resumes it.
        payload = interrupt(
            {
                "deal_id": state["deal_id"],
                "reason": "Policy guardrail triggered",
                "gate_triggers": state.get("gate_triggers", []),
                "counter_offers": state.get("counter_offers", []),
            }
        )
        decision = DealDecisionRequest.model_validate(payload)
        offers = [CounterOffer.model_validate(o) for o in state["counter_offers"]]
        status: DealStatus
        selected_option: str | None = decision.selected_option
        profit_preserved = 0

        if decision.action == "counter_offer":
            chosen = next(
                (o for o in offers if o.option_id == decision.selected_option),
                offers[0],
            )
            status = "vp_counter_offered"
            selected_option = chosen.option_id
            profit_preserved = chosen.profit_preserved_cents
            summary = f"VP counter-offered {chosen.label} ({decision.approver_name})"
        elif decision.action == "approve_exception":
            status = "vp_approved"
            selected_option = "buyer_ask"
            profit_preserved = 0
            summary = f"VP approved exception ({decision.approver_name})"
        else:
            status = "rejected"
            selected_option = None
            profit_preserved = 0
            summary = f"Deal rejected by {decision.approver_name}"

        return {
            "decision": decision.model_dump(),
            "status": status,
            "selected_option": selected_option,
            "approver_name": decision.approver_name,
            "approval_note": decision.approval_note or None,
            "profit_preserved_cents": profit_preserved,
            "trace": _append_trace(state, "vp_approval_gate", "completed", 1, summary),
        }

    def node_draft_reply(state: DealGraphState) -> dict[str, Any]:
        t0 = time.perf_counter()
        req = DealEvaluateRequest.model_validate(state["request"])
        asks = ParsedAsk.model_validate(state["parsed_asks"])
        econ = EconomicsSnapshot.model_validate(state["economics"])
        offers = [CounterOffer.model_validate(o) for o in state["counter_offers"]]
        status: DealStatus = state.get("status", "auto_approved")
        selected_option = state.get("selected_option")
        chosen: CounterOffer | None = None
        if selected_option in ("option_a", "option_b", "option_c"):
            chosen = next((o for o in offers if o.option_id == selected_option), None)

        emit("stage", {"node": "draft_reply", "state": "running"})
        subject, body = build_deterministic_reply(
            client_name=req.client_name,
            deal_title=req.deal_title,
            sender_name=(
                DealDecisionRequest.model_validate(state["decision"]).sender_name
                if state.get("decision")
                else req.sender_name
            ),
            status=status,
            buyer_economics=econ,
            asks=asks,
            selected_offer=chosen,
            counter_offers=offers,
            approver_name=state.get("approver_name"),
            approval_note=state.get("approval_note"),
        )
        subject, body, source = maybe_refine_reply_with_llm(
            settings=settings,
            subject=subject,
            deterministic_body=body,
        )
        summary = f"Diplomatic reply drafted ({source})"
        ms = _elapsed_ms(t0)
        emit(
            "stage",
            {"node": "draft_reply", "state": "completed", "duration_ms": ms, "summary": summary},
        )
        return {
            "reply_subject": subject,
            "draft_reply": body,
            "reply_source": source,
            "trace": _append_trace(state, "draft_reply", "completed", ms, summary),
        }

    workflow = StateGraph(DealGraphState)
    workflow.add_node("parse_asks", node_parse_asks)
    workflow.add_node("compute_economics", node_compute_economics)
    workflow.add_node("select_give_gets", node_select_give_gets)
    workflow.add_node("policy_floor_gate", node_policy_floor_gate)
    workflow.add_node("vp_approval_gate", node_vp_approval_gate)
    workflow.add_node("draft_reply", node_draft_reply)

    workflow.add_edge(START, "parse_asks")
    workflow.add_edge("parse_asks", "compute_economics")
    workflow.add_edge("compute_economics", "select_give_gets")
    workflow.add_edge("select_give_gets", "policy_floor_gate")
    workflow.add_conditional_edges(
        "policy_floor_gate",
        route_after_gate,
        {"vp_approval_gate": "vp_approval_gate", "draft_reply": "draft_reply"},
    )
    workflow.add_edge("vp_approval_gate", "draft_reply")
    workflow.add_edge("draft_reply", END)

    return workflow.compile(checkpointer=checkpointer or MemorySaver())


class DealEngine:
    """Wrapper executing evaluate and resume transitions with bounded checkpoint memory."""

    MAX_CHECKPOINT_THREADS = 200

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.checkpointer = MemorySaver()
        self._thread_order: deque[str] = deque()
        self._cp_lock = threading.Lock()

    def _delete_thread(self, thread_id: str) -> None:
        if hasattr(self.checkpointer, "delete_thread"):
            self.checkpointer.delete_thread(thread_id)
            return
        storage = getattr(self.checkpointer, "storage", None)
        if isinstance(storage, dict):
            storage.pop(thread_id, None)
        writes = getattr(self.checkpointer, "writes", None)
        if isinstance(writes, dict):
            stale_keys = [k for k in writes if isinstance(k, tuple) and k and k[0] == thread_id]
            for k in stale_keys:
                writes.pop(k, None)

    def _track_thread(self, thread_id: str) -> None:
        with self._cp_lock:
            if thread_id in self._thread_order:
                self._thread_order.remove(thread_id)
            self._thread_order.append(thread_id)
            while len(self._thread_order) > self.MAX_CHECKPOINT_THREADS:
                evicted = self._thread_order.popleft()
                self._delete_thread(evicted)

    def _release_thread(self, thread_id: str) -> None:
        with self._cp_lock:
            if thread_id in self._thread_order:
                self._thread_order.remove(thread_id)
            self._delete_thread(thread_id)

    def evaluate(
        self,
        *,
        deal_id: str,
        workspace_id: str,
        request: DealEvaluateRequest,
        rules: WorkspaceRules,
        event_hook: Callable[[dict[str, Any]], None] | None = None,
    ) -> dict[str, Any]:
        graph = build_deal_graph(
            self.settings,
            checkpointer=self.checkpointer,
            event_hook=event_hook,
        )
        config = {"configurable": {"thread_id": deal_id}}
        initial: DealGraphState = {
            "deal_id": deal_id,
            "workspace_id": workspace_id,
            "request": request.model_dump(),
            "rules": rules.model_dump(),
            "trace": [],
        }
        result = graph.invoke(initial, config=config)

        # If paused at interrupt(), pre-build a preview reply for the recommended option
        if result.get("status") == "awaiting_vp_approval":
            self._track_thread(deal_id)
            asks = ParsedAsk.model_validate(result["parsed_asks"])
            econ = EconomicsSnapshot.model_validate(result["economics"])
            offers = [CounterOffer.model_validate(o) for o in result["counter_offers"]]
            subject, body = build_deterministic_reply(
                client_name=request.client_name,
                deal_title=request.deal_title,
                sender_name=request.sender_name,
                status="awaiting_vp_approval",
                buyer_economics=econ,
                asks=asks,
                selected_offer=offers[0] if offers else None,
                counter_offers=offers,
            )
            result["reply_subject"] = subject
            result["draft_reply"] = body
            result["reply_source"] = "deterministic"
            result["profit_preserved_cents"] = 0
        else:
            # Release completed auto-approved threads immediately to keep memory bounded
            self._release_thread(deal_id)
            result["profit_preserved_cents"] = 0

        return dict(result)

    def resume_decision(
        self,
        *,
        deal_id: str,
        client_name: str,
        deal_title: str,
        currency: Currency,
        buyer_economics: EconomicsSnapshot,
        asks: ParsedAsk,
        counter_offers: list[CounterOffer],
        gate_triggers: list[GateTrigger],
        prior_trace: list[GraphTraceStep],
        decision: DealDecisionRequest,
    ) -> dict[str, Any]:
        """Resume a paused deal either via live LangGraph Command(resume=...) or hydrated fallback."""
        graph = build_deal_graph(self.settings, checkpointer=self.checkpointer)
        config = {"configurable": {"thread_id": deal_id}}
        snapshot = graph.get_state(config)

        if snapshot and snapshot.next:
            try:
                resumed = graph.invoke(Command(resume=decision.model_dump()), config=config)
                return dict(resumed)
            finally:
                self._release_thread(deal_id)

        # Stateless serverless fallback (e.g. cold Lambda on Vercel after evaluation).
        status: DealStatus
        selected_option: str | None = decision.selected_option
        chosen: CounterOffer | None = None
        profit_preserved = 0

        if decision.action == "counter_offer":
            chosen = next(
                (o for o in counter_offers if o.option_id == decision.selected_option),
                counter_offers[0],
            )
            status = "vp_counter_offered"
            selected_option = chosen.option_id
            profit_preserved = chosen.profit_preserved_cents
            gate_summary = f"VP counter-offered {chosen.label} ({decision.approver_name})"
        elif decision.action == "approve_exception":
            status = "vp_approved"
            selected_option = "buyer_ask"
            profit_preserved = 0
            gate_summary = f"VP approved exception ({decision.approver_name})"
        else:
            status = "rejected"
            selected_option = None
            profit_preserved = 0
            gate_summary = f"Deal rejected by {decision.approver_name}"

        subject, body = build_deterministic_reply(
            client_name=client_name,
            deal_title=deal_title,
            sender_name=decision.sender_name,
            status=status,
            buyer_economics=buyer_economics,
            asks=asks,
            selected_offer=chosen,
            counter_offers=counter_offers,
            approver_name=decision.approver_name,
            approval_note=decision.approval_note or None,
        )
        subject, body, source = maybe_refine_reply_with_llm(
            settings=self.settings,
            subject=subject,
            deterministic_body=body,
        )
        updated_trace = [t.model_dump() for t in prior_trace]
        updated_trace.append(
            GraphTraceStep(
                node="vp_approval_gate",
                status="completed",
                duration_ms=1,
                summary=gate_summary,
            ).model_dump()
        )
        updated_trace.append(
            GraphTraceStep(
                node="draft_reply",
                status="completed",
                duration_ms=1,
                summary=f"Diplomatic reply drafted ({source})",
            ).model_dump()
        )
        return {
            "status": status,
            "selected_option": selected_option,
            "approver_name": decision.approver_name,
            "approval_note": decision.approval_note or None,
            "profit_preserved_cents": profit_preserved,
            "reply_subject": subject,
            "draft_reply": body,
            "reply_source": source,
            "trace": updated_trace,
        }

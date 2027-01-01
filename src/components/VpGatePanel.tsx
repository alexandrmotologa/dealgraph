"use client";

import { useState } from "react";
import { CheckCircle, PauseCircle, Prohibit, ShieldWarning } from "@phosphor-icons/react";
import type { CounterOffer, DealDecisionPayload, DealRecord, OptionId } from "@/lib/types";

interface Props {
  deal: DealRecord;
  selectedOption: OptionId;
  senderName: string;
  submitting: boolean;
  onDecide: (payload: DealDecisionPayload) => Promise<void>;
}

export function VpGatePanel({
  deal,
  selectedOption,
  senderName,
  submitting,
  onDecide,
}: Props) {
  const [approverName, setApproverName] = useState("Elena Vance, VP Sales");
  const [approvalNote, setApprovalNote] = useState("");
  const [error, setError] = useState("");

  const chosen: CounterOffer | undefined = deal.counter_offers.find(
    (o) => o.option_id === selectedOption
  );

  async function runAction(action: DealDecisionPayload["action"]) {
    const cleanApprover = approverName.trim();
    if (cleanApprover.length < 2) {
      setError("Enter the approver name before recording a decision.");
      return;
    }
    setError("");
    await onDecide({
      action,
      selected_option:
        action === "counter_offer"
          ? selectedOption
          : action === "approve_exception"
            ? "buyer_ask"
            : null,
      approver_name: cleanApprover,
      approval_note: approvalNote.trim(),
      sender_name: senderName || "Commercial Desk",
    });
  }

  if (deal.status !== "awaiting_vp_approval") {
    return (
      <section className="dg-card p-5" aria-label="Approval status summary">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-2 text-[#0f172a]">
            <CheckCircle size={20} weight="fill" className="shrink-0 text-[#047857]" />
            <h2 className="font-serif text-lg font-semibold">
              {deal.status === "auto_approved"
                ? "Auto-Approved Under Workspace Policy"
                : deal.status === "vp_counter_offered"
                  ? "Counter-Offer Approved by VP"
                  : deal.status === "vp_approved"
                    ? "Exception Approved by VP"
                    : "Deal Declined at VP Gate"}
            </h2>
          </div>
          {deal.approver_name && (
            <span className="text-xs font-medium text-[#475569]">
              Reviewer: {deal.approver_name}
            </span>
          )}
        </div>
        {deal.approval_note && (
          <p className="mt-2 rounded-md border border-[#e2dfd7] bg-[#f8f7f4] px-3 py-2 text-sm text-[#475569]">
            {deal.approval_note}
          </p>
        )}
      </section>
    );
  }

  return (
    <section
      className="dg-card border-[#fde68a] bg-[#fffbeb]/50 p-5"
      aria-label="HITL VP Approval Gate"
    >
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-2">
          <PauseCircle size={22} weight="fill" className="shrink-0 text-[#b45309]" />
          <h2 className="font-serif text-xl font-semibold text-[#0f172a]">
            HITL VP Approval Gate Paused
          </h2>
        </div>
        <span className="dg-control-nowrap inline-flex items-center gap-1 rounded-full border border-[#fde68a] bg-[#fffbeb] px-2.5 py-0.5 text-xs font-medium text-[#b45309]">
          <ShieldWarning size={14} weight="fill" />
          {deal.gate_triggers.length} rule(s) triggered
        </span>
      </div>

      <ul className="mt-3 grid grid-cols-1 gap-2 p-0 sm:grid-cols-2">
        {deal.gate_triggers.map((t) => (
          <li
            key={t.code}
            className={`list-none rounded-md border px-3 py-2 text-xs ${
              t.severity === "high"
                ? "border-[#fecdd3] bg-[#fff1f2] text-[#9f1239]"
                : "border-[#fde68a] bg-white text-[#78350f]"
            }`}
          >
            <div className="font-semibold">{t.title}</div>
            <div className="mt-0.5 opacity-90">{t.detail}</div>
          </li>
        ))}
      </ul>

      <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div>
          <label
            htmlFor="approver-name"
            className="mb-1 block text-xs font-medium text-[#0f172a]"
          >
            Approver Name & Role
          </label>
          <input
            id="approver-name"
            type="text"
            className="dg-input"
            value={approverName}
            onChange={(e) => setApproverName(e.target.value)}
            placeholder="Elena Vance, VP Sales"
          />
        </div>
        <div>
          <label
            htmlFor="approval-note"
            className="mb-1 block text-xs font-medium text-[#0f172a]"
          >
            Decision Note (included in memo)
          </label>
          <input
            id="approval-note"
            type="text"
            className="dg-input"
            value={approvalNote}
            onChange={(e) => setApprovalNote(e.target.value)}
            placeholder="Hold margin floor; allow prepay trade only."
          />
        </div>
      </div>

      {error && (
        <p role="alert" className="mt-2 text-xs font-medium text-[#9f1239]">
          {error}
        </p>
      )}

      <div className="mt-4 flex flex-wrap items-center gap-2.5">
        <button
          type="button"
          disabled={submitting}
          onClick={() => runAction("counter_offer")}
          className="dg-btn-primary"
        >
          <CheckCircle size={16} weight="bold" />
          {submitting
            ? "Resuming Graph..."
            : `Approve Counter: ${chosen?.label ?? "Selected Option"}`}
        </button>

        <button
          type="button"
          disabled={submitting}
          onClick={() => runAction("approve_exception")}
          className="dg-btn-secondary"
        >
          Approve Buyer Exception
        </button>

        <button
          type="button"
          disabled={submitting}
          onClick={() => runAction("reject")}
          className="dg-btn-secondary border-[#fecdd3] text-[#9f1239] hover:bg-[#fff1f2]"
        >
          <Prohibit size={15} />
          Reject Ask
        </button>
      </div>
    </section>
  );
}

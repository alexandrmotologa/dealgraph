"use client";

import { CheckCircle, CircleDashed, PauseCircle, Spinner } from "@phosphor-icons/react";
import type { GraphTraceStep } from "@/lib/types";

export interface PipelineNodeState {
  id: string;
  label: string;
  status: "idle" | "running" | "completed" | "paused";
  durationMs?: number;
  summary?: string;
}

export const PIPELINE_NODES: Array<{ id: string; label: string }> = [
  { id: "parse_asks", label: "Parse Asks" },
  { id: "compute_economics", label: "Margin Math" },
  { id: "select_give_gets", label: "Give-Get Matrix" },
  { id: "policy_floor_gate", label: "Policy Gate" },
  { id: "vp_approval_gate", label: "VP HITL" },
  { id: "draft_reply", label: "Draft Reply" },
];

export function buildNodesFromTrace(
  trace: GraphTraceStep[],
  status: string,
  liveStates: Record<string, { state: "running" | "completed" | "paused"; duration_ms?: number; summary?: string }>
): PipelineNodeState[] {
  const byNode = new Map<string, GraphTraceStep>();
  for (const step of trace) {
    byNode.set(step.node, step);
  }
  return PIPELINE_NODES.map((n) => {
    const live = liveStates[n.id];
    const done = byNode.get(n.id);
    if (live?.state === "running") {
      return { ...n, status: "running", durationMs: live.duration_ms, summary: live.summary };
    }
    if (done) {
      return {
        ...n,
        status: done.status === "paused" ? "paused" : "completed",
        durationMs: done.duration_ms,
        summary: done.summary,
      };
    }
    if (n.id === "vp_approval_gate" && status === "awaiting_vp_approval") {
      return { ...n, status: "paused", summary: "Awaiting VP decision" };
    }
    if (live) {
      return { ...n, status: live.state, durationMs: live.duration_ms, summary: live.summary };
    }
    return { ...n, status: "idle" };
  });
}

export function PipelineBar({ nodes }: { nodes: PipelineNodeState[] }) {
  return (
    <div
      className="dg-card px-4 py-3"
      role="region"
      aria-label="LangGraph evaluation pipeline"
    >
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
        {nodes.map((node) => {
          const isRunning = node.status === "running";
          const isDone = node.status === "completed";
          const isPaused = node.status === "paused";
          const tone = isDone
            ? "border-[#a7f3d0] bg-[#ecfdf5] text-[#047857]"
            : isPaused
              ? "border-[#fde68a] bg-[#fffbeb] text-[#b45309]"
              : isRunning
                ? "border-[#cbd5e1] bg-[#f1f5f9] text-[#0b1628]"
                : "border-[#e2dfd7] bg-[#f8f7f4] text-[#475569]";
          return (
            <div
              key={node.id}
              className={`flex min-w-0 flex-col gap-1 rounded-md border px-2.5 py-2 ${tone}`}
              title={node.summary || node.label}
            >
              <div className="flex items-center justify-between gap-1.5">
                <span className="inline-flex min-w-0 items-center gap-1.5 text-xs font-medium">
                  {isDone && <CheckCircle size={14} weight="fill" className="shrink-0" />}
                  {isPaused && <PauseCircle size={14} weight="fill" className="shrink-0" />}
                  {isRunning && (
                    <Spinner size={14} className="dg-running-dot shrink-0 animate-spin" />
                  )}
                  {node.status === "idle" && (
                    <CircleDashed size={14} className="shrink-0 opacity-70" />
                  )}
                  <span className="truncate">{node.label}</span>
                </span>
                {typeof node.durationMs === "number" && (
                  <span className="font-mono text-[10px] dg-tabular opacity-80">
                    {node.durationMs}ms
                  </span>
                )}
              </div>
              <p className="m-0 truncate text-[11px] opacity-85">
                {node.summary || (node.status === "idle" ? "Pending" : node.status)}
              </p>
            </div>
          );
        })}
      </div>
    </div>
  );
}

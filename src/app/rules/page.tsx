"use client";

import { useEffect, useState } from "react";
import { CheckCircle, FloppyDisk, WarningCircle } from "@phosphor-icons/react";
import { fetchRules, saveRules } from "@/lib/api";
import type { GiveGetRule, WorkspaceRules } from "@/lib/types";

export default function RulesPage() {
  const [rules, setRules] = useState<WorkspaceRules | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    let active = true;
    fetchRules()
      .then((data) => {
        if (!active) return;
        setRules(data);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to load workspace rules.");
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  function updateRuleItem(index: number, patch: Partial<GiveGetRule>) {
    if (!rules) return;
    const next = [...rules.give_get_rules];
    next[index] = { ...next[index], ...patch };
    setRules({ ...rules, give_get_rules: next });
  }

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    if (!rules) return;
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const saved = await saveRules({
        floor_margin_bps: rules.floor_margin_bps,
        max_discount_auto_bps: rules.max_discount_auto_bps,
        max_net_days_auto: rules.max_net_days_auto,
        baseline_net_days: rules.baseline_net_days,
        cost_of_capital_bps: rules.cost_of_capital_bps,
        give_get_rules: rules.give_get_rules,
      });
      setRules(saved);
      setNotice("Workspace policy guardrails saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save workspace rules.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-serif text-[clamp(1.75rem,3vw,2.25rem)] font-semibold tracking-tight text-[#0f172a]">
          Playbook Policy Floors &amp; Give-Get Rules
        </h1>
        <p className="mt-1.5 max-w-[65ch] text-sm text-[#475569] sm:text-base">
          Configure the workspace margin floor, rep self-approval ceilings, working-capital cost of
          capital, and reciprocal concession playbooks enforced by the LangGraph policy gate.
        </p>
      </div>

      {loading && (
        <div className="dg-card p-6 text-sm text-[#475569]">Loading workspace rules...</div>
      )}

      {!loading && rules && (
        <form onSubmit={handleSave} className="space-y-6">
          <section className="dg-card p-5">
            <h2 className="font-serif text-xl font-semibold text-[#0f172a]">
              Policy Thresholds
            </h2>
            <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
              <div>
                <label htmlFor="floor-margin" className="mb-1 block text-xs font-medium text-[#0f172a]">
                  Floor Margin (%)
                </label>
                <input
                  id="floor-margin"
                  type="number"
                  min={0}
                  max={95}
                  step={0.5}
                  className="dg-input font-mono dg-tabular"
                  value={(rules.floor_margin_bps / 100).toString()}
                  onChange={(e) =>
                    setRules({
                      ...rules,
                      floor_margin_bps: Math.round(Number(e.target.value || 0) * 100),
                    })
                  }
                />
              </div>

              <div>
                <label htmlFor="max-disc" className="mb-1 block text-xs font-medium text-[#0f172a]">
                  Auto-Approve Discount (%)
                </label>
                <input
                  id="max-disc"
                  type="number"
                  min={0}
                  max={50}
                  step={0.5}
                  className="dg-input font-mono dg-tabular"
                  value={(rules.max_discount_auto_bps / 100).toString()}
                  onChange={(e) =>
                    setRules({
                      ...rules,
                      max_discount_auto_bps: Math.round(Number(e.target.value || 0) * 100),
                    })
                  }
                />
              </div>

              <div>
                <label htmlFor="max-net" className="mb-1 block text-xs font-medium text-[#0f172a]">
                  Max Auto Net Days
                </label>
                <input
                  id="max-net"
                  type="number"
                  min={0}
                  max={180}
                  className="dg-input font-mono dg-tabular"
                  value={rules.max_net_days_auto}
                  onChange={(e) =>
                    setRules({ ...rules, max_net_days_auto: Number(e.target.value || 0) })
                  }
                />
              </div>

              <div>
                <label htmlFor="base-net" className="mb-1 block text-xs font-medium text-[#0f172a]">
                  Baseline Net Days
                </label>
                <input
                  id="base-net"
                  type="number"
                  min={0}
                  max={90}
                  className="dg-input font-mono dg-tabular"
                  value={rules.baseline_net_days}
                  onChange={(e) =>
                    setRules({ ...rules, baseline_net_days: Number(e.target.value || 0) })
                  }
                />
              </div>

              <div>
                <label htmlFor="coc" className="mb-1 block text-xs font-medium text-[#0f172a]">
                  Cost of Capital (%/yr)
                </label>
                <input
                  id="coc"
                  type="number"
                  min={0}
                  max={30}
                  step={0.25}
                  className="dg-input font-mono dg-tabular"
                  value={(rules.cost_of_capital_bps / 100).toString()}
                  onChange={(e) =>
                    setRules({
                      ...rules,
                      cost_of_capital_bps: Math.round(Number(e.target.value || 0) * 100),
                    })
                  }
                />
              </div>
            </div>
          </section>

          <section className="dg-card p-5">
            <h2 className="font-serif text-xl font-semibold text-[#0f172a]">
              Reciprocal Give-Get Trade Rules
            </h2>
            <p className="mt-1 text-sm text-[#475569]">
              Edit paired trade language surfaced when buyers ask for concessions.
            </p>
            <div className="mt-4 space-y-3">
              {rules.give_get_rules.map((item, idx) => (
                <div
                  key={item.rule_id}
                  className="grid grid-cols-1 gap-3 rounded-md border border-[#e2dfd7] bg-[#f8f7f4] p-3.5 lg:grid-cols-12 lg:items-center"
                >
                  <div className="lg:col-span-2">
                    <div className="font-mono text-xs font-semibold text-[#0f172a]">
                      {item.rule_id}
                    </div>
                    <span className="dg-control-nowrap mt-1 inline-flex rounded-full border border-[#e2dfd7] bg-white px-2 py-0.5 text-[11px] text-[#475569]">
                      {item.trigger_type}
                    </span>
                  </div>
                  <div className="lg:col-span-4">
                    <label
                      htmlFor={`give-${idx}`}
                      className="mb-1 block text-[11px] font-medium text-[#475569]"
                    >
                      Give
                    </label>
                    <input
                      id={`give-${idx}`}
                      type="text"
                      className="dg-input text-xs"
                      value={item.give_summary}
                      onChange={(e) => updateRuleItem(idx, { give_summary: e.target.value })}
                    />
                  </div>
                  <div className="lg:col-span-4">
                    <label
                      htmlFor={`get-${idx}`}
                      className="mb-1 block text-[11px] font-medium text-[#475569]"
                    >
                      Required Get
                    </label>
                    <input
                      id={`get-${idx}`}
                      type="text"
                      className="dg-input text-xs"
                      value={item.get_summary}
                      onChange={(e) => updateRuleItem(idx, { get_summary: e.target.value })}
                    />
                  </div>
                  <div className="lg:col-span-2">
                    <label
                      htmlFor={`max-${idx}`}
                      className="mb-1 block text-[11px] font-medium text-[#475569]"
                    >
                      Max Discount (%)
                    </label>
                    <input
                      id={`max-${idx}`}
                      type="number"
                      min={0}
                      max={50}
                      step={0.5}
                      className="dg-input font-mono text-xs dg-tabular"
                      value={(item.max_discount_bps / 100).toString()}
                      onChange={(e) =>
                        updateRuleItem(idx, {
                          max_discount_bps: Math.round(Number(e.target.value || 0) * 100),
                        })
                      }
                    />
                  </div>
                </div>
              ))}
            </div>
          </section>

          {error && (
            <div
              role="alert"
              className="flex items-center gap-2 rounded-md border border-[#fecdd3] bg-[#fff1f2] px-3 py-2 text-xs font-medium text-[#9f1239]"
            >
              <WarningCircle size={15} weight="fill" className="shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {notice && !error && (
            <div
              role="status"
              className="flex items-center gap-2 rounded-md border border-[#a7f3d0] bg-[#ecfdf5] px-3 py-2 text-xs font-medium text-[#047857]"
            >
              <CheckCircle size={15} weight="fill" className="shrink-0" />
              <span>{notice}</span>
            </div>
          )}

          <div className="flex justify-end">
            <button type="submit" disabled={saving} className="dg-btn-primary">
              <FloppyDisk size={16} />
              {saving ? "Saving Rules..." : "Save Playbook Rules"}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}

"use client";

import { ArrowRight, TrendDown, WarningCircle, CheckCircle } from "@phosphor-icons/react";
import { formatBps, formatMoney } from "@/lib/format";
import type { EconomicsSnapshot } from "@/lib/types";

interface Props {
  economics: EconomicsSnapshot;
}

export function MarginWaterfall({ economics: e }: Props) {
  const maxVal = Math.max(e.list_price_cents, 1);
  const rows = [
    {
      label: "List Price",
      amount: e.list_price_cents,
      barPct: 100,
      tone: "bg-[#0b1628]",
      note: `Baseline margin ${formatBps(e.baseline_margin_bps)}`,
    },
    {
      label: `Discount (${formatBps(e.discount_bps)})`,
      amount: -e.discount_amount_cents,
      barPct: Math.min(100, (e.discount_amount_cents / maxVal) * 100),
      tone: "bg-[#9f1239]",
      note: `Net price ${formatMoney(e.net_price_cents, e.currency)}`,
    },
    {
      label: "Direct Delivery Cost",
      amount: -e.direct_cost_cents,
      barPct: Math.min(100, (e.direct_cost_cents / maxVal) * 100),
      tone: "bg-[#64748b]",
      note: "Core delivery & COGS",
    },
    ...(e.scope_addon_cost_cents > 0
      ? [
          {
            label: "Unpriced Scope Adds",
            amount: -e.scope_addon_cost_cents,
            barPct: Math.min(100, (e.scope_addon_cost_cents / maxVal) * 100),
            tone: "bg-[#b45309]",
            note: "Requested without extra fee",
          },
        ]
      : []),
    {
      label: `Working-Capital Cost (Net-${e.payment_terms_days})`,
      amount: -e.financing_cost_cents,
      barPct: Math.min(100, Math.max(e.financing_cost_cents > 0 ? 1.5 : 0, (e.financing_cost_cents / maxVal) * 100)),
      tone: "bg-[#b45309]",
      note:
        e.extra_days > 0
          ? `${e.extra_days} extra days @ ${formatBps(e.annual_cost_of_capital_bps)}/yr`
          : `Within Net-${e.baseline_net_days} baseline`,
    },
    {
      label: "Effective Net Profit",
      amount: e.effective_profit_cents,
      barPct: Math.min(100, (Math.max(0, e.effective_profit_cents) / maxVal) * 100),
      tone: e.below_floor ? "bg-[#9f1239]" : "bg-[#047857]",
      note: `${formatBps(e.effective_margin_bps)} vs ${formatBps(e.floor_margin_bps)} floor`,
    },
  ];

  return (
    <section className="dg-card p-5" aria-label="Before and after margin waterfall">
      <div className="flex flex-col gap-3 border-b border-[#e2dfd7] pb-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="font-serif text-xl font-semibold text-[#0f172a]">
            Margin & Cashflow Waterfall
          </h2>
          <p className="mt-1 text-sm text-[#475569]">
            Exact integer-cent impact of the buyer&apos;s raw request before reciprocal trades.
          </p>
        </div>

        <span
          className={`dg-control-nowrap inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium ${
            e.below_floor
              ? "border-[#fecdd3] bg-[#fff1f2] text-[#9f1239]"
              : "border-[#a7f3d0] bg-[#ecfdf5] text-[#047857]"
          }`}
        >
          {e.below_floor ? (
            <WarningCircle size={15} weight="fill" />
          ) : (
            <CheckCircle size={15} weight="fill" />
          )}
          {e.below_floor
            ? `Below ${formatBps(e.floor_margin_bps)} Floor`
            : `Above ${formatBps(e.floor_margin_bps)} Floor`}
        </span>
      </div>

      {/* Before vs After Summary Strip */}
      <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div className="rounded-md border border-[#e2dfd7] bg-[#f8f7f4] px-3.5 py-3">
          <div className="text-xs font-medium text-[#475569]">Gross Margin Shift</div>
          <div className="mt-1 flex flex-wrap items-center gap-1.5 font-mono text-base font-semibold dg-tabular">
            <span className="text-[#0f172a]">{formatBps(e.baseline_margin_bps)}</span>
            <ArrowRight size={14} className="text-[#475569]" />
            <span className={e.below_floor ? "text-[#9f1239]" : "text-[#047857]"}>
              {formatBps(e.effective_margin_bps)}
            </span>
          </div>
        </div>

        <div className="rounded-md border border-[#e2dfd7] bg-[#f8f7f4] px-3.5 py-3">
          <div className="text-xs font-medium text-[#475569]">Original Profit Erased</div>
          <div className="mt-1 flex items-center gap-1.5 font-mono text-base font-semibold dg-tabular">
            <TrendDown
              size={15}
              className={e.profit_erosion_bps > 0 ? "text-[#9f1239]" : "text-[#047857]"}
            />
            <span className={e.profit_erosion_bps > 0 ? "text-[#9f1239]" : "text-[#047857]"}>
              {e.profit_erosion_bps > 0 ? `-${formatBps(e.profit_erosion_bps)}` : "0.0%"}
            </span>
            <span className="text-xs font-normal text-[#475569]">
              ({formatMoney(e.profit_delta_cents, e.currency)})
            </span>
          </div>
        </div>

        <div className="rounded-md border border-[#e2dfd7] bg-[#f8f7f4] px-3.5 py-3">
          <div className="text-xs font-medium text-[#475569]">Break-Even Volume Needed</div>
          <div className="mt-1 font-mono text-base font-semibold text-[#0f172a] dg-tabular">
            {e.break_even_deals_bps
              ? `${(e.break_even_deals_bps / 10000).toFixed(2)}x deals`
              : "Unrecoverable (< 0)"}
          </div>
        </div>
      </div>

      {/* Horizontal Waterfall Bars */}
      <div className="mt-5 space-y-3">
        {rows.map((row) => (
          <div key={row.label} className="grid grid-cols-1 gap-1.5 sm:grid-cols-[210px_1fr_140px] sm:items-center sm:gap-4">
            <div className="min-w-0">
              <div className="truncate text-sm font-medium text-[#0f172a]">{row.label}</div>
              <div className="truncate text-xs text-[#475569]">{row.note}</div>
            </div>
            <div className="h-3.5 w-full overflow-hidden rounded-sm bg-[#efede8]">
              <div
                className={`h-full rounded-sm transition-all duration-300 ${row.tone}`}
                style={{ width: `${Math.max(row.amount === 0 ? 0 : 1, row.barPct)}%` }}
              />
            </div>
            <div
              className={`font-mono text-sm font-semibold dg-tabular sm:text-right ${
                row.amount < 0 ? "text-[#9f1239]" : "text-[#0f172a]"
              }`}
            >
              {formatMoney(row.amount, e.currency)}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

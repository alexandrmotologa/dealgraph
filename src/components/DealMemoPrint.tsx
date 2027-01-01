"use client";

import { formatBps, formatDateShort, formatMoney, statusLabel } from "@/lib/format";
import type { DealRecord } from "@/lib/types";

export function DealMemoPrint({ deal }: { deal: DealRecord }) {
  const e = deal.economics;
  const chosen = deal.counter_offers.find((o) => o.option_id === deal.selected_option);

  return (
    <article className="hidden print-only text-[#0f172a]">
      <div className="border-b-2 border-[#0b1628] pb-3">
        <div className="flex items-baseline justify-between">
          <h1 className="font-serif text-2xl font-bold">Deal Approval Memo</h1>
          <span className="font-mono text-xs">{deal.deal_id}</span>
        </div>
        <p className="mt-1 text-sm text-[#475569]">
          {deal.client_name} · {deal.deal_title} · {formatDateShort(deal.created_at)}
        </p>
      </div>

      <div className="mt-4 grid grid-cols-3 gap-3 text-xs">
        <div className="rounded border border-[#cbd5e1] p-2.5">
          <div className="text-[#475569]">Status</div>
          <div className="mt-0.5 font-semibold">{statusLabel(deal.status)}</div>
        </div>
        <div className="rounded border border-[#cbd5e1] p-2.5">
          <div className="text-[#475569]">Approver</div>
          <div className="mt-0.5 font-semibold">{deal.approver_name || "Pending VP review"}</div>
        </div>
        <div className="rounded border border-[#cbd5e1] p-2.5">
          <div className="text-[#475569]">Profit Preserved</div>
          <div className="mt-0.5 font-mono font-semibold">
            {formatMoney(deal.profit_preserved_cents, deal.currency)}
          </div>
        </div>
      </div>

      <table className="mt-5 w-full border-collapse text-xs">
        <thead>
          <tr className="border-b border-[#0b1628] text-left">
            <th className="py-1.5">Commercial Metric</th>
            <th className="py-1.5 text-right">Buyer Raw Ask</th>
            <th className="py-1.5 text-right">{chosen ? chosen.label : "Recommended Option"}</th>
          </tr>
        </thead>
        <tbody className="font-mono dg-tabular">
          <tr className="border-b border-[#e2dfd7]">
            <td className="py-1.5 font-sans">Net Contract Value</td>
            <td className="py-1.5 text-right">{formatMoney(e.net_price_cents, deal.currency)}</td>
            <td className="py-1.5 text-right">
              {formatMoney(
                (chosen ?? deal.counter_offers[0])?.economics.net_price_cents ?? e.net_price_cents,
                deal.currency
              )}
            </td>
          </tr>
          <tr className="border-b border-[#e2dfd7]">
            <td className="py-1.5 font-sans">Payment Terms</td>
            <td className="py-1.5 text-right">Net-{e.payment_terms_days}</td>
            <td className="py-1.5 text-right">
              Net-{(chosen ?? deal.counter_offers[0])?.payment_terms_days ?? e.payment_terms_days}
            </td>
          </tr>
          <tr className="border-b border-[#e2dfd7]">
            <td className="py-1.5 font-sans">Working-Capital Cost</td>
            <td className="py-1.5 text-right">
              {formatMoney(e.financing_cost_cents, deal.currency)}
            </td>
            <td className="py-1.5 text-right">
              {formatMoney(
                (chosen ?? deal.counter_offers[0])?.economics.financing_cost_cents ?? 0,
                deal.currency
              )}
            </td>
          </tr>
          <tr className="border-b border-[#e2dfd7]">
            <td className="py-1.5 font-sans">Effective Margin</td>
            <td className="py-1.5 text-right">{formatBps(e.effective_margin_bps)}</td>
            <td className="py-1.5 text-right">
              {formatBps(
                (chosen ?? deal.counter_offers[0])?.economics.effective_margin_bps ??
                  e.effective_margin_bps
              )}
            </td>
          </tr>
        </tbody>
      </table>

      {deal.approval_note && (
        <p className="mt-4 text-xs">
          <strong>Approval note:</strong> {deal.approval_note}
        </p>
      )}

      <div className="mt-5 border-t border-[#cbd5e1] pt-3">
        <h2 className="font-serif text-base font-semibold">Approved Reply Text</h2>
        <p className="mt-1 text-xs font-medium">Subject: {deal.reply_subject}</p>
        <pre className="mt-2 whitespace-pre-wrap font-sans text-xs leading-relaxed">
          {deal.draft_reply}
        </pre>
      </div>
    </article>
  );
}

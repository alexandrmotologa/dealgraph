"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { DownloadSimple, Printer, Trash, WarningCircle } from "@phosphor-icons/react";
import { DealMemoPrint } from "@/components/DealMemoPrint";
import { deleteDealById, exportCsvUrl, fetchDeals } from "@/lib/api";
import {
  formatBps,
  formatDateShort,
  formatMoney,
  statusLabel,
  statusToneClass,
} from "@/lib/format";
import type { Currency, DealListResponse, DealRecord, DealStatus } from "@/lib/types";

const STATUS_FILTERS: Array<{ value: DealStatus | ""; label: string }> = [
  { value: "", label: "All Deals" },
  { value: "awaiting_vp_approval", label: "VP Gate Paused" },
  { value: "vp_counter_offered", label: "Counter-Offered" },
  { value: "auto_approved", label: "Auto-Approved" },
  { value: "vp_approved", label: "Exception" },
  { value: "rejected", label: "Rejected" },
];

export default function LedgerPage() {
  const [statusFilter, setStatusFilter] = useState<DealStatus | "">("");
  const [data, setData] = useState<DealListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [printDeal, setPrintDeal] = useState<DealRecord | null>(null);

  const load = useCallback(async (filter: DealStatus | "") => {
    setLoading(true);
    setError("");
    try {
      const res = await fetchDeals({ limit: 50, offset: 0, status: filter });
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load deal ledger.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load(statusFilter);
  }, [load, statusFilter]);

  async function handleDelete(dealId: string) {
    try {
      await deleteDealById(dealId);
      await load(statusFilter);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete deal.");
    }
  }

  function handlePrintMemo(deal: DealRecord) {
    setPrintDeal(deal);
    setTimeout(() => {
      window.print();
    }, 60);
  }

  return (
    <div className="space-y-6">
      <div className="no-print space-y-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h1 className="font-serif text-[clamp(1.75rem,3vw,2.25rem)] font-semibold tracking-tight text-[#0f172a]">
              Approved Deals Ledger &amp; A4 Memos
            </h1>
            <p className="mt-1.5 max-w-[64ch] text-sm text-[#475569] sm:text-base">
              Audit historical concession requests, track profit preserved against raw buyer asks,
              and export formula-safe CSV logs or printable A4 approval memos.
            </p>
          </div>
          <a href={exportCsvUrl(statusFilter)} className="dg-btn-primary no-underline">
            <DownloadSimple size={16} />
            Export CSV
          </a>
        </div>

        {/* Summary Strip */}
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div className="dg-card px-4 py-3.5">
            <div className="text-xs font-medium text-[#475569]">Deals Recorded</div>
            <div className="mt-1 font-mono text-xl font-semibold text-[#0f172a] dg-tabular">
              {data ? data.total : 0}
            </div>
          </div>
          <div className="dg-card px-4 py-3.5">
            <div className="text-xs font-medium text-[#475569]">Profit Preserved (by Currency)</div>
            <div className="mt-1 flex flex-wrap items-baseline gap-x-3 gap-y-0.5 font-mono text-lg font-semibold text-[#047857] dg-tabular">
              {(() => {
                const map = data?.profit_preserved_by_currency;
                const entries = map ? Object.entries(map).filter(([, v]) => v !== 0) : [];
                if (entries.length === 0) {
                  return <span>EUR 0.00</span>;
                }
                return entries.map(([cur, cents]) => (
                  <span key={cur}>{formatMoney(cents, cur as Currency)}</span>
                ));
              })()}
            </div>
          </div>
          <div className="dg-card px-4 py-3.5">
            <div className="text-xs font-medium text-[#475569]">Awaiting VP Review</div>
            <div className="mt-1 font-mono text-xl font-semibold text-[#b45309] dg-tabular">
              {data?.counts_by_status?.awaiting_vp_approval ?? 0}
            </div>
          </div>
        </div>

        {/* Status Filter Tabs */}
        <div className="flex flex-wrap gap-2" role="tablist" aria-label="Filter deals by status">
          {STATUS_FILTERS.map((f) => {
            const active = statusFilter === f.value;
            return (
              <button
                key={f.label}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setStatusFilter(f.value)}
                className={`dg-control-nowrap rounded-full border px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                  active
                    ? "border-[#0b1628] bg-[#0b1628] text-white"
                    : "border-[#e2dfd7] bg-white text-[#0f172a] hover:bg-[#f3f1ec]"
                }`}
              >
                {f.label}
              </button>
            );
          })}
        </div>

        {error && (
          <div
            role="alert"
            className="flex items-center gap-2 rounded-md border border-[#fecdd3] bg-[#fff1f2] px-3 py-2 text-xs font-medium text-[#9f1239]"
          >
            <WarningCircle size={15} weight="fill" className="shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {loading ? (
          <div className="dg-card p-6 text-sm text-[#475569]">Loading ledger...</div>
        ) : !data || data.items.length === 0 ? (
          <div className="dg-card p-8 text-center">
            <h2 className="font-serif text-lg font-semibold text-[#0f172a]">
              No deals recorded yet
            </h2>
            <p className="mt-1 text-sm text-[#475569]">
              Evaluate a buyer pushback email in the Deal Desk to build your audit ledger.
            </p>
            <div className="mt-4">
              <Link href="/" className="dg-btn-primary no-underline">
                Open Deal Desk
              </Link>
            </div>
          </div>
        ) : (
          <div className="dg-card overflow-x-auto">
            <table className="w-full min-w-[760px] border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-[#e2dfd7] bg-[#f8f7f4] text-xs font-semibold text-[#475569]">
                  <th className="px-4 py-3">Client / Deal</th>
                  <th className="px-4 py-3">Raw Ask</th>
                  <th className="px-4 py-3">Margin Shift</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Profit Saved</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#e2dfd7]">
                {data.items.map((item) => (
                  <tr key={item.deal_id} className="hover:bg-[#f8f7f4]/60">
                    <td className="px-4 py-3">
                      <div className="font-medium text-[#0f172a]">{item.client_name}</div>
                      <div className="text-xs text-[#475569]">
                        {item.deal_title} · {formatDateShort(item.created_at)}
                      </div>
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-[#0f172a] dg-tabular">
                      <div>
                        -{formatBps(item.parsed_asks.discount_bps)} · Net-
                        {item.parsed_asks.payment_terms_days}
                      </div>
                      <div className="text-[#475569]">
                        {formatMoney(item.list_price_cents, item.currency)}
                      </div>
                    </td>
                    <td className="px-4 py-3 font-mono text-xs dg-tabular">
                      <span className="text-[#475569]">
                        {formatBps(item.economics.baseline_margin_bps)}
                      </span>
                      {" -> "}
                      <span
                        className={
                          item.economics.below_floor
                            ? "font-semibold text-[#9f1239]"
                            : "font-semibold text-[#047857]"
                        }
                      >
                        {formatBps(item.economics.effective_margin_bps)}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`dg-control-nowrap inline-flex rounded-full border px-2.5 py-0.5 text-xs font-medium ${statusToneClass(
                          item.status
                        )}`}
                      >
                        {statusLabel(item.status)}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-xs font-semibold text-[#047857] dg-tabular">
                      {item.profit_preserved_cents > 0 ? "+" : ""}
                      {formatMoney(item.profit_preserved_cents, item.currency)}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center justify-end gap-1.5">
                        <button
                          type="button"
                          onClick={() => handlePrintMemo(item)}
                          className="dg-btn-secondary px-2.5 py-1.5 text-xs"
                          title="Print A4 Memo"
                        >
                          <Printer size={14} />
                          Memo
                          <span className="sr-only"> for {item.client_name}</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDelete(item.deal_id)}
                          className="dg-btn-secondary px-2 py-1.5 text-xs text-[#9f1239] hover:bg-[#fff1f2]"
                          aria-label={`Delete deal ${item.deal_id}`}
                          title="Delete deal"
                        >
                          <Trash size={14} />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {printDeal && <DealMemoPrint deal={printDeal} />}
    </div>
  );
}

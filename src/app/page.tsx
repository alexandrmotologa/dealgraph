"use client";

import { useEffect, useState } from "react";
import {
  ArrowClockwise,
  CheckCircle,
  EnvelopeSimple,
  Lightning,
  Sparkle,
  WarningCircle,
} from "@phosphor-icons/react";
import { DealMemoPrint } from "@/components/DealMemoPrint";
import { GiveGetCards } from "@/components/GiveGetCards";
import { MarginWaterfall } from "@/components/MarginWaterfall";
import {
  PipelineBar,
  buildNodesFromTrace,
} from "@/components/PipelineBar";
import { ReplyComposer } from "@/components/ReplyComposer";
import { VpGatePanel } from "@/components/VpGatePanel";
import { evaluateDealStream, fetchScenarios, submitDealDecision } from "@/lib/api";
import {
  centsToMajorInput,
  formatBps,
  formatMoney,
  parseMajorToCents,
  statusLabel,
  statusToneClass,
} from "@/lib/format";
import type {
  Currency,
  DealDecisionPayload,
  DealRecord,
  OptionId,
  ScenarioPreset,
} from "@/lib/types";

type LiveNodeMap = Record<
  string,
  { state: "running" | "completed" | "paused"; duration_ms?: number; summary?: string }
>;

export default function DealDeskPage() {
  const [scenarios, setScenarios] = useState<ScenarioPreset[]>([]);
  const [activeScenarioId, setActiveScenarioId] = useState<string>("");
  const [clientName, setClientName] = useState("Nordwerk Logistics GmbH");
  const [dealTitle, setDealTitle] = useState("Enterprise Analytics Rollout (Phase 1)");
  const [currency, setCurrency] = useState<Currency>("EUR");
  const [listPriceMajor, setListPriceMajor] = useState("48000");
  const [directCostMajor, setDirectCostMajor] = useState("27840");
  const [senderName, setSenderName] = useState("Commercial Desk");
  const [buyerMessage, setBuyerMessage] = useState(
    "Hi team, we reviewed your EUR 48,000 proposal with our CFO and operations lead. We like the implementation plan, however our procurement gate requires a 25% discount and Net-90 payment terms to sign this week. Let us know if you can issue an updated order form with those terms by Friday."
  );

  const [evaluating, setEvaluating] = useState(false);
  const [deciding, setDeciding] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [liveNodes, setLiveNodes] = useState<LiveNodeMap>({});
  const [deal, setDeal] = useState<DealRecord | null>(null);
  const [selectedOption, setSelectedOption] = useState<OptionId>("option_a");

  useEffect(() => {
    let active = true;
    fetchScenarios()
      .then((list) => {
        if (!active) return;
        setScenarios(list);
        if (list.length > 0) {
          setActiveScenarioId(list[0].id);
        }
      })
      .catch(() => {
        // Keep editable defaults if API is still warming up
      });
    return () => {
      active = false;
    };
  }, []);

  function applyScenario(preset: ScenarioPreset) {
    setActiveScenarioId(preset.id);
    setClientName(preset.client_name);
    setDealTitle(preset.deal_title);
    setCurrency(preset.currency);
    setListPriceMajor(centsToMajorInput(preset.list_price_cents));
    setDirectCostMajor(centsToMajorInput(preset.direct_cost_cents));
    setBuyerMessage(preset.buyer_message);
    setError("");
    setNotice(`Loaded scenario: ${preset.title}`);
  }

  async function handleEvaluate(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setNotice("");

    const listCents = parseMajorToCents(listPriceMajor);
    const costCents = parseMajorToCents(directCostMajor);
    if (!listCents || listCents <= 0) {
      setError("Enter a valid positive list price (e.g. 48000).");
      return;
    }
    if (costCents === null || costCents < 0 || costCents >= listCents) {
      setError("Direct delivery cost must be 0 or higher and strictly below list price.");
      return;
    }
    if (clientName.trim().length < 2) {
      setError("Enter a client name (at least 2 characters).");
      return;
    }
    if (buyerMessage.trim().length < 10) {
      setError("Paste the buyer's pushback email (at least 10 characters).");
      return;
    }

    setEvaluating(true);
    setLiveNodes({});
    setDeal(null);

    try {
      const result = await evaluateDealStream(
        {
          client_name: clientName.trim(),
          deal_title: dealTitle.trim(),
          currency,
          list_price_cents: listCents,
          direct_cost_cents: costCents,
          buyer_message: buyerMessage.trim(),
          sender_name: senderName.trim() || "Commercial Desk",
        },
        (ev) => {
          setLiveNodes((prev) => ({
            ...prev,
            [ev.node]: {
              state: ev.state,
              duration_ms: ev.duration_ms,
              summary: ev.summary,
            },
          }));
        }
      );
      setDeal(result);
      setSelectedOption("option_a");
      setNotice(
        result.status === "awaiting_vp_approval"
          ? "Evaluation complete. Policy gate paused awaiting VP decision."
          : "Evaluation complete. Deal cleared workspace policy guardrails."
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to evaluate deal email.");
    } finally {
      setEvaluating(false);
    }
  }

  async function handleDecision(payload: DealDecisionPayload) {
    if (!deal) return;
    setError("");
    setNotice("");
    setDeciding(true);
    try {
      const updated = await submitDealDecision(deal.deal_id, payload);
      setDeal(updated);
      if (
        updated.selected_option === "option_a" ||
        updated.selected_option === "option_b" ||
        updated.selected_option === "option_c"
      ) {
        setSelectedOption(updated.selected_option);
      }
      setNotice(`Decision recorded: ${statusLabel(updated.status)}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit approval decision.");
    } finally {
      setDeciding(false);
    }
  }

  const pipelineNodes = buildNodesFromTrace(
    deal?.trace || [],
    deal?.status || "",
    liveNodes
  );

  const previewListCents = parseMajorToCents(listPriceMajor);
  const previewCostCents = parseMajorToCents(directCostMajor);
  const previewMarginPct =
    previewListCents && previewCostCents !== null && previewCostCents < previewListCents
      ? (((previewListCents - previewCostCents) / previewListCents) * 100).toFixed(1)
      : null;

  return (
    <div className="space-y-6">
      <div className="no-print space-y-6">
        {/* Page Heading + Scenario Bar */}
        <section className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <h1 className="font-serif text-[clamp(1.75rem,3vw,2.35rem)] font-semibold leading-tight tracking-tight text-[#0f172a]">
              B2B Deal-Desk &amp; Give-Get Studio
            </h1>
            <p className="mt-1.5 max-w-[66ch] text-sm text-[#475569] sm:text-base">
              Paste a buyer discount or Net-90 pushback email to inspect exact integer-cent margin
              erosion, generate reciprocal counter-offers, and route floor breaches through a VP
              approval gate.
            </p>
          </div>

          {deal && (
            <div className="flex items-center gap-2">
              <span
                className={`dg-control-nowrap inline-flex items-center rounded-full border px-3 py-1 text-xs font-medium ${statusToneClass(
                  deal.status
                )}`}
              >
                {statusLabel(deal.status)}
              </span>
              <span className="font-mono text-xs text-[#475569] dg-tabular">{deal.deal_id}</span>
            </div>
          )}
        </section>

        {/* Scenario Presets */}
        {scenarios.length > 0 && (
          <div className="grid grid-cols-1 gap-2.5 md:grid-cols-3">
            {scenarios.map((sc) => {
              const active = activeScenarioId === sc.id;
              return (
                <button
                  key={sc.id}
                  type="button"
                  onClick={() => applyScenario(sc)}
                  className={`flex flex-col rounded-lg border px-3.5 py-2.5 text-left transition-colors cursor-pointer ${
                    active
                      ? "border-[#0b1628] bg-white shadow-[0_1px_4px_rgba(11,22,40,0.08)]"
                      : "border-[#e2dfd7] bg-[#ffffff]/80 hover:border-[#9e9788] hover:bg-white"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate text-sm font-semibold text-[#0f172a]">
                      {sc.title}
                    </span>
                    <span className="dg-control-nowrap rounded-full border border-[#e2dfd7] bg-[#f8f7f4] px-2 py-0.5 text-[11px] font-medium text-[#475569]">
                      {sc.region}
                    </span>
                  </div>
                  <p className="mt-1 line-clamp-2 text-xs text-[#475569]">{sc.summary}</p>
                </button>
              );
            })}
          </div>
        )}

        {/* Intake Form */}
        <form onSubmit={handleEvaluate} className="dg-card p-5" aria-label="Buyer email intake">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-12">
            <div className="lg:col-span-4">
              <label htmlFor="client-name" className="mb-1 block text-xs font-medium text-[#0f172a]">
                Buyer / Client Name
              </label>
              <input
                id="client-name"
                type="text"
                className="dg-input"
                value={clientName}
                onChange={(e) => setClientName(e.target.value)}
                required
                maxLength={160}
              />
            </div>

            <div className="lg:col-span-4">
              <label htmlFor="deal-title" className="mb-1 block text-xs font-medium text-[#0f172a]">
                Deal Title
              </label>
              <input
                id="deal-title"
                type="text"
                className="dg-input"
                value={dealTitle}
                onChange={(e) => setDealTitle(e.target.value)}
                maxLength={200}
              />
            </div>

            <div className="lg:col-span-4">
              <label htmlFor="sender-name" className="mb-1 block text-xs font-medium text-[#0f172a]">
                Reply Sender Signature
              </label>
              <input
                id="sender-name"
                type="text"
                className="dg-input"
                value={senderName}
                onChange={(e) => setSenderName(e.target.value)}
                maxLength={80}
              />
            </div>

            <div className="lg:col-span-2">
              <label htmlFor="currency" className="mb-1 block text-xs font-medium text-[#0f172a]">
                Currency
              </label>
              <select
                id="currency"
                className="dg-input"
                value={currency}
                onChange={(e) => setCurrency(e.target.value as Currency)}
              >
                <option value="EUR">EUR</option>
                <option value="USD">USD</option>
                <option value="GBP">GBP</option>
              </select>
            </div>

            <div className="lg:col-span-4">
              <label htmlFor="list-price" className="mb-1 block text-xs font-medium text-[#0f172a]">
                List Price ({currency})
              </label>
              <input
                id="list-price"
                type="text"
                inputMode="decimal"
                className="dg-input font-mono dg-tabular"
                value={listPriceMajor}
                onChange={(e) => setListPriceMajor(e.target.value)}
                placeholder="48000"
                required
              />
            </div>

            <div className="lg:col-span-4">
              <label htmlFor="direct-cost" className="mb-1 block text-xs font-medium text-[#0f172a]">
                Direct Delivery Cost ({currency})
              </label>
              <input
                id="direct-cost"
                type="text"
                inputMode="decimal"
                className="dg-input font-mono dg-tabular"
                value={directCostMajor}
                onChange={(e) => setDirectCostMajor(e.target.value)}
                placeholder="27840"
                required
              />
            </div>

            <div className="flex flex-col justify-end lg:col-span-2">
              <div className="rounded-md border border-[#e2dfd7] bg-[#f8f7f4] px-3 py-2 text-center">
                <div className="text-[11px] font-medium text-[#475569]">Baseline Margin</div>
                <div className="font-mono text-sm font-semibold text-[#0f172a] dg-tabular">
                  {previewMarginPct ? `${previewMarginPct}%` : "N/A"}
                </div>
              </div>
            </div>

            <div className="md:col-span-2 lg:col-span-12">
              <div className="mb-1 flex items-center justify-between gap-2">
                <label
                  htmlFor="buyer-message"
                  className="inline-flex items-center gap-1.5 text-xs font-medium text-[#0f172a]"
                >
                  <EnvelopeSimple size={14} />
                  Buyer Pushback Email
                </label>
                <span className="font-mono text-[11px] text-[#475569] dg-tabular">
                  {buyerMessage.length}/4000
                </span>
              </div>
              <textarea
                id="buyer-message"
                rows={4}
                maxLength={4000}
                className="dg-input resize-y"
                value={buyerMessage}
                onChange={(e) => setBuyerMessage(e.target.value)}
                placeholder="Paste the client email requesting a discount, Net-90 terms, or added scope..."
                required
              />
            </div>
          </div>

          {error && (
            <div
              role="alert"
              className="mt-3 flex items-center gap-2 rounded-md border border-[#fecdd3] bg-[#fff1f2] px-3 py-2 text-xs font-medium text-[#9f1239]"
            >
              <WarningCircle size={15} weight="fill" className="shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {notice && !error && (
            <div
              role="status"
              className="mt-3 flex items-center gap-2 rounded-md border border-[#a7f3d0] bg-[#ecfdf5] px-3 py-2 text-xs font-medium text-[#047857]"
            >
              <CheckCircle size={15} weight="fill" className="shrink-0" />
              <span>{notice}</span>
            </div>
          )}

          <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
            <p className="m-0 text-xs text-[#475569]">
              Deterministic parser + exact integer-cent math run with zero external LLM key.
            </p>
            <div className="flex items-center gap-2">
              <button
                type="button"
                className="dg-btn-secondary"
                disabled={evaluating}
                onClick={() => {
                  setDeal(null);
                  setLiveNodes({});
                  setError("");
                  setNotice("");
                }}
              >
                <ArrowClockwise size={15} />
                Reset View
              </button>
              <button type="submit" disabled={evaluating} className="dg-btn-primary">
                <Lightning size={15} weight="fill" />
                {evaluating ? "Evaluating Graph..." : "Run Deal-Desk Graph"}
              </button>
            </div>
          </div>
        </form>

        {/* Live LangGraph Pipeline Strip */}
        <PipelineBar nodes={pipelineNodes} />

        {/* Empty Prompt Before First Run */}
        {!deal && !evaluating && (
          <div className="dg-card flex flex-col items-start justify-between gap-3 border-dashed border-[#c9c4b8] bg-[#ffffff]/70 p-6 sm:flex-row sm:items-center">
            <div className="flex items-start gap-3">
              <Sparkle size={20} className="mt-0.5 shrink-0 text-[#b45309]" />
              <div>
                <h2 className="font-serif text-lg font-semibold text-[#0f172a]">
                  Ready to evaluate buyer pushback
                </h2>
                <p className="mt-0.5 text-sm text-[#475569]">
                  Pick one of the EU/US presets above or paste your own email, then run the graph to
                  inspect margin erosion and reciprocal Give-Get options.
                </p>
              </div>
            </div>
          </div>
        )}

        {/* Evaluation Output */}
        {deal && (
          <div className="space-y-6">
            {/* Extracted Signals Strip */}
            <section className="dg-card p-4" aria-label="Extracted buyer asks">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-sm font-semibold text-[#0f172a]">Extracted Buyer Asks</h2>
                <span className="font-mono text-xs text-[#475569] dg-tabular">
                  {formatMoney(deal.list_price_cents, deal.currency)} list · Floor{" "}
                  {formatBps(deal.floor_margin_bps)}
                </span>
              </div>
              <div className="mt-2.5 flex flex-wrap gap-2">
                <span className="dg-control-nowrap rounded-full border border-[#e2dfd7] bg-[#f8f7f4] px-2.5 py-1 font-mono text-xs text-[#0f172a] dg-tabular">
                  Discount: {formatBps(deal.parsed_asks.discount_bps)}
                </span>
                <span className="dg-control-nowrap rounded-full border border-[#e2dfd7] bg-[#f8f7f4] px-2.5 py-1 font-mono text-xs text-[#0f172a] dg-tabular">
                  Terms: Net-{deal.parsed_asks.payment_terms_days}
                </span>
                <span className="dg-control-nowrap rounded-full border border-[#e2dfd7] bg-[#f8f7f4] px-2.5 py-1 font-mono text-xs text-[#0f172a] dg-tabular">
                  Term: {deal.parsed_asks.term_months} mo
                </span>
                {deal.parsed_asks.scope_additions.map((s) => (
                  <span
                    key={s}
                    className="dg-control-nowrap rounded-full border border-[#fde68a] bg-[#fffbeb] px-2.5 py-1 text-xs font-medium text-[#b45309]"
                  >
                    + {s}
                  </span>
                ))}
                {deal.parsed_asks.sla_details.map((s) => (
                  <span
                    key={s}
                    className="dg-control-nowrap rounded-full border border-[#fecdd3] bg-[#fff1f2] px-2.5 py-1 text-xs font-medium text-[#9f1239]"
                  >
                    SLA: {s}
                  </span>
                ))}
                {deal.parsed_asks.case_study_offered && (
                  <span className="dg-control-nowrap rounded-full border border-[#a7f3d0] bg-[#ecfdf5] px-2.5 py-1 text-xs font-medium text-[#047857]">
                    Case Study Offered
                  </span>
                )}
              </div>
            </section>

            {/* Margin Waterfall */}
            <MarginWaterfall economics={deal.economics} />

            {/* 3 Give-Get Counter-Offer Cards */}
            <GiveGetCards
              offers={deal.counter_offers}
              selectedOption={selectedOption}
              onSelect={setSelectedOption}
              locked={deal.status !== "awaiting_vp_approval"}
            />

            {/* HITL VP Approval Gate */}
            <VpGatePanel
              deal={deal}
              selectedOption={selectedOption}
              senderName={senderName}
              submitting={deciding}
              onDecide={handleDecision}
            />

            {/* Diplomatic Reply & Memo */}
            <ReplyComposer deal={deal} />
          </div>
        )}
      </div>

      {deal && <DealMemoPrint deal={deal} />}
    </div>
  );
}

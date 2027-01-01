"use client";

import { CheckCircle, Handshake, ShieldCheck, WarningCircle } from "@phosphor-icons/react";
import { formatBps, formatMoney } from "@/lib/format";
import type { CounterOffer, OptionId } from "@/lib/types";

interface Props {
  offers: CounterOffer[];
  selectedOption: OptionId;
  onSelect: (optionId: OptionId) => void;
  locked?: boolean;
}

export function GiveGetCards({ offers, selectedOption, onSelect, locked = false }: Props) {
  return (
    <section aria-label="Reciprocal Give-Get counter-offers">
      <div className="mb-3 flex flex-col gap-1 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h2 className="font-serif text-xl font-semibold text-[#0f172a]">
            Reciprocal Give-Get Counter-Offers
          </h2>
          <p className="mt-0.5 text-sm text-[#475569]">
            No free concessions. Every price or term trade requires a matching buyer commitment.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {offers.map((offer) => {
          const isSelected = selectedOption === offer.option_id;
          return (
            <button
              key={offer.option_id}
              type="button"
              disabled={locked}
              onClick={() => onSelect(offer.option_id)}
              className={`group flex h-full w-full flex-col rounded-lg border p-4 text-left transition-all ${
                isSelected
                  ? "border-[#0b1628] bg-white shadow-[0_4px_14px_rgba(11,22,40,0.08)]"
                  : "border-[#e2dfd7] bg-white hover:border-[#9e9788]"
              } ${locked ? "cursor-default" : "cursor-pointer"}`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="dg-control-nowrap inline-flex items-center gap-1 rounded-full border border-[#e2dfd7] bg-[#f8f7f4] px-2.5 py-0.5 text-xs font-medium text-[#0f172a]">
                  <Handshake size={13} />
                  {offer.tier}
                </span>
                {offer.recommended && (
                  <span className="dg-control-nowrap inline-flex items-center gap-1 rounded-full border border-[#a7f3d0] bg-[#ecfdf5] px-2.5 py-0.5 text-xs font-medium text-[#047857]">
                    <ShieldCheck size={13} weight="fill" />
                    Recommended
                  </span>
                )}
              </div>

              <h3 className="mt-3 font-serif text-lg font-semibold text-[#0f172a]">
                {offer.label}
              </h3>

              <div className="mt-3 grid grid-cols-2 gap-2 rounded-md border border-[#e2dfd7] bg-[#f8f7f4] p-2.5">
                <div>
                  <div className="text-[11px] font-medium text-[#475569]">Effective Margin</div>
                  <div
                    className={`font-mono text-base font-semibold dg-tabular ${
                      offer.passes_floor ? "text-[#047857]" : "text-[#9f1239]"
                    }`}
                  >
                    {formatBps(offer.economics.effective_margin_bps)}
                  </div>
                </div>
                <div>
                  <div className="text-[11px] font-medium text-[#475569]">vs Buyer Ask</div>
                  <div className="font-mono text-base font-semibold text-[#0b1628] dg-tabular">
                    {offer.profit_preserved_cents >= 0 ? "+" : ""}
                    {formatMoney(offer.profit_preserved_cents, offer.economics.currency)}
                  </div>
                </div>
              </div>

              <dl className="mt-3 space-y-2 text-xs leading-relaxed">
                <div>
                  <dt className="font-semibold text-[#0f172a]">Give</dt>
                  <dd className="m-0 text-[#475569]">{offer.give_summary}</dd>
                </div>
                <div>
                  <dt className="font-semibold text-[#0f172a]">Required Get</dt>
                  <dd className="m-0 text-[#475569]">{offer.get_summary}</dd>
                </div>
              </dl>

              <ul className="mt-3 list-none space-y-1 p-0 text-xs text-[#475569]">
                {offer.conditions.map((c) => (
                  <li key={c} className="flex items-start gap-1.5">
                    <CheckCircle size={13} className="mt-0.5 shrink-0 text-[#047857]" />
                    <span>{c}</span>
                  </li>
                ))}
              </ul>

              <div className="mt-auto flex items-center justify-between gap-2 border-t border-[#e2dfd7] pt-3 text-xs">
                <span className="font-mono text-[#475569] dg-tabular">
                  {formatMoney(offer.economics.net_price_cents, offer.economics.currency)} · Net-
                  {offer.payment_terms_days}
                </span>
                <span
                  className={`dg-control-nowrap inline-flex items-center gap-1 font-medium ${
                    offer.passes_floor ? "text-[#047857]" : "text-[#9f1239]"
                  }`}
                >
                  {offer.passes_floor ? (
                    <CheckCircle size={14} weight="fill" />
                  ) : (
                    <WarningCircle size={14} weight="fill" />
                  )}
                  {isSelected ? "Selected" : offer.passes_floor ? "Floor Pass" : "Floor Breach"}
                </span>
              </div>
            </button>
          );
        })}
      </div>
    </section>
  );
}

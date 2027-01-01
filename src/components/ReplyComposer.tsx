"use client";

import { useState } from "react";
import { Check, Copy, FileText, Printer } from "@phosphor-icons/react";
import type { DealRecord } from "@/lib/types";

interface Props {
  deal: DealRecord;
}

export function ReplyComposer({ deal }: Props) {
  const [copied, setCopied] = useState(false);

  const fullText = `Subject: ${deal.reply_subject || ""}\n\n${deal.draft_reply || ""}`;

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(fullText);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  }

  return (
    <section className="dg-card p-5" aria-label="Diplomatic reply composer">
      <div className="flex flex-col gap-3 border-b border-[#e2dfd7] pb-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="font-serif text-xl font-semibold text-[#0f172a]">
            Diplomatic Reply & A4 Deal Memo
          </h2>
          <p className="mt-0.5 text-sm text-[#475569]">
            Plain-text customer email generated from the selected terms ({deal.reply_source}).
          </p>
        </div>

        <div className="no-print flex flex-wrap items-center gap-2">
          <button type="button" onClick={handleCopy} className="dg-btn-primary">
            {copied ? <Check size={15} weight="bold" /> : <Copy size={15} />}
            {copied ? "Copied Email" : "Copy Email"}
          </button>
          <button
            type="button"
            onClick={() => window.print()}
            className="dg-btn-secondary"
          >
            <Printer size={15} />
            Print A4 Memo
          </button>
          <a
            href={`/api/deals/${encodeURIComponent(deal.deal_id)}/memo`}
            className="dg-btn-secondary no-underline"
          >
            <FileText size={15} />
            Download MD
          </a>
        </div>
      </div>

      <div className="mt-4 rounded-md border border-[#e2dfd7] bg-[#f8f7f4] p-4">
        <div className="border-b border-[#e2dfd7] pb-2 text-sm">
          <span className="font-medium text-[#475569]">Subject: </span>
          <span className="font-serif font-semibold text-[#0f172a]">
            {deal.reply_subject || "Commercial Terms Proposal"}
          </span>
        </div>
        <pre className="mt-3 whitespace-pre-wrap break-words font-sans text-sm leading-relaxed text-[#0f172a]">
          {deal.draft_reply}
        </pre>
      </div>
    </section>
  );
}

import type { Currency, DealStatus } from "./types";

export function formatMoney(cents: number, currency: Currency): string {
  const sign = cents < 0 ? "-" : "";
  const abs = Math.abs(Math.round(cents));
  const major = Math.floor(abs / 100);
  const minor = abs % 100;
  return `${sign}${currency} ${major.toLocaleString("en-US")}.${String(minor).padStart(2, "0")}`;
}

export function formatMoneyCompact(cents: number, currency: Currency): string {
  const sign = cents < 0 ? "-" : "";
  const abs = Math.abs(Math.round(cents));
  const major = Math.floor(abs / 100);
  const minor = abs % 100;
  if (minor === 0) {
    return `${sign}${currency} ${major.toLocaleString("en-US")}`;
  }
  return `${sign}${currency} ${major.toLocaleString("en-US")}.${String(minor).padStart(2, "0")}`;
}

export function formatBps(bps: number): string {
  const sign = bps < 0 ? "-" : "";
  const abs = Math.abs(Math.round(bps));
  const pct = (abs / 100).toFixed(1);
  return `${sign}${pct}%`;
}

export function formatDateShort(iso: string): string {
  try {
    return new Intl.DateTimeFormat("en-GB", {
      day: "2-digit",
      month: "short",
      year: "numeric",
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}

export function statusLabel(status: DealStatus): string {
  switch (status) {
    case "awaiting_vp_approval":
      return "VP Gate Paused";
    case "auto_approved":
      return "Auto-Approved";
    case "vp_counter_offered":
      return "VP Counter-Offered";
    case "vp_approved":
      return "Exception Approved";
    case "rejected":
      return "Rejected";
    default:
      return "Draft";
  }
}

export function statusToneClass(status: DealStatus): string {
  switch (status) {
    case "auto_approved":
    case "vp_counter_offered":
      return "bg-emerald-50 text-emerald-800 border-emerald-200";
    case "awaiting_vp_approval":
      return "bg-amber-50 text-amber-800 border-amber-200";
    case "vp_approved":
      return "bg-slate-100 text-slate-800 border-slate-300";
    case "rejected":
      return "bg-rose-50 text-rose-800 border-rose-200";
    default:
      return "bg-slate-50 text-slate-700 border-slate-200";
  }
}

export function parseMajorToCents(raw: string): number | null {
  const cleaned = raw.replace(/[\s,]/g, "");
  if (!cleaned || !/^\d+(\.\d{1,2})?$/.test(cleaned)) {
    return null;
  }
  const [whole, frac = ""] = cleaned.split(".");
  return parseInt(whole, 10) * 100 + parseInt(frac.padEnd(2, "0"), 10);
}

export function centsToMajorInput(cents: number): string {
  const major = Math.floor(cents / 100);
  const minor = cents % 100;
  return minor === 0 ? String(major) : `${major}.${String(minor).padStart(2, "0")}`;
}

import type {
  DealDecisionPayload,
  DealEvaluatePayload,
  DealListResponse,
  DealRecord,
  DealStatus,
  ScenarioPreset,
  StreamStageEvent,
  WorkspaceRules,
} from "./types";

const BASE = (process.env.NEXT_PUBLIC_API_BASE_URL || "").replace(/\/$/, "");

function apiUrl(path: string): string {
  return `${BASE}${path}`;
}

async function parseErrorMessage(resp: Response): Promise<string> {
  try {
    const data = await resp.json();
    if (typeof data?.detail === "string") {
      if (Array.isArray(data?.errors) && data.errors.length > 0) {
        const first = data.errors[0];
        return `${data.detail}: ${first.field ? `${first.field} - ` : ""}${first.message}`;
      }
      return data.detail;
    }
  } catch {
    // ignore JSON error
  }
  return `Request failed (${resp.status})`;
}

export async function fetchScenarios(): Promise<ScenarioPreset[]> {
  const resp = await fetch(apiUrl("/api/scenarios"), { cache: "no-store" });
  if (!resp.ok) throw new Error(await parseErrorMessage(resp));
  return resp.json();
}

export async function fetchRules(workspaceId = "default"): Promise<WorkspaceRules> {
  const resp = await fetch(apiUrl("/api/rules"), {
    headers: { "X-Dealgraph-Workspace": workspaceId },
    cache: "no-store",
  });
  if (!resp.ok) throw new Error(await parseErrorMessage(resp));
  return resp.json();
}

export async function saveRules(
  payload: Omit<WorkspaceRules, "workspace_id" | "updated_at">,
  workspaceId = "default"
): Promise<WorkspaceRules> {
  const resp = await fetch(apiUrl("/api/rules"), {
    method: "PUT",
    headers: {
      "Content-Type": "application/json",
      "X-Dealgraph-Workspace": workspaceId,
    },
    body: JSON.stringify(payload),
  });
  if (!resp.ok) throw new Error(await parseErrorMessage(resp));
  return resp.json();
}

export async function evaluateDealStream(
  payload: DealEvaluatePayload,
  onStage: (ev: StreamStageEvent) => void,
  workspaceId = "default"
): Promise<DealRecord> {
  const resp = await fetch(apiUrl("/api/deals/evaluate/stream"), {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Dealgraph-Workspace": workspaceId,
      Accept: "text/event-stream",
    },
    body: JSON.stringify(payload),
  });

  if (!resp.ok || !resp.body) {
    throw new Error(await parseErrorMessage(resp));
  }

  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let finalDeal: DealRecord | null = null;
  let streamError: string | null = null;

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const chunks = buffer.split("\n\n");
    buffer = chunks.pop() || "";

    for (const chunk of chunks) {
      const lines = chunk.split("\n");
      let eventType = "stage";
      let dataRaw = "";
      for (const line of lines) {
        if (line.startsWith("event:")) {
          eventType = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          dataRaw += line.slice(5).trim();
        }
      }
      if (!dataRaw) continue;
      const parsed = JSON.parse(dataRaw);
      if (eventType === "stage") {
        onStage(parsed as StreamStageEvent);
      } else if (eventType === "result" && parsed.deal) {
        finalDeal = parsed.deal as DealRecord;
      } else if (eventType === "error") {
        streamError = parsed.message || "Evaluation failed.";
      }
    }
  }

  if (streamError) throw new Error(streamError);
  if (!finalDeal) throw new Error("Evaluation stream ended without a deal record.");
  return finalDeal;
}

export async function submitDealDecision(
  dealId: string,
  payload: DealDecisionPayload,
  workspaceId = "default"
): Promise<DealRecord> {
  const resp = await fetch(apiUrl(`/api/deals/${encodeURIComponent(dealId)}/decision`), {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Dealgraph-Workspace": workspaceId,
    },
    body: JSON.stringify(payload),
  });
  if (!resp.ok) throw new Error(await parseErrorMessage(resp));
  return resp.json();
}

export async function fetchDeals(params: {
  limit?: number;
  offset?: number;
  status?: DealStatus | "";
  workspaceId?: string;
}): Promise<DealListResponse> {
  const qs = new URLSearchParams();
  qs.set("limit", String(params.limit ?? 25));
  qs.set("offset", String(params.offset ?? 0));
  if (params.status) qs.set("status", params.status);

  const resp = await fetch(apiUrl(`/api/deals?${qs.toString()}`), {
    headers: { "X-Dealgraph-Workspace": params.workspaceId || "default" },
    cache: "no-store",
  });
  if (!resp.ok) throw new Error(await parseErrorMessage(resp));
  return resp.json();
}

export async function fetchDealById(dealId: string, workspaceId = "default"): Promise<DealRecord> {
  const resp = await fetch(apiUrl(`/api/deals/${encodeURIComponent(dealId)}`), {
    headers: { "X-Dealgraph-Workspace": workspaceId },
    cache: "no-store",
  });
  if (!resp.ok) throw new Error(await parseErrorMessage(resp));
  return resp.json();
}

export async function deleteDealById(dealId: string, workspaceId = "default"): Promise<void> {
  const resp = await fetch(apiUrl(`/api/deals/${encodeURIComponent(dealId)}`), {
    method: "DELETE",
    headers: { "X-Dealgraph-Workspace": workspaceId },
  });
  if (!resp.ok) throw new Error(await parseErrorMessage(resp));
}

export function exportCsvUrl(status?: DealStatus | ""): string {
  const qs = status ? `?status=${encodeURIComponent(status)}` : "";
  return apiUrl(`/api/deals/export.csv${qs}`);
}

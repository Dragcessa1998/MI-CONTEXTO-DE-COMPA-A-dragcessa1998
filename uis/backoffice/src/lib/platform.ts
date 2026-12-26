import { AUTH_API_URL, authenticatedHeaders, clearExpiredSession } from "@/lib/auth";

export class PlatformError extends Error {
  constructor(message: string, public readonly status?: number) {
    super(message);
  }
}

async function request<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(`${AUTH_API_URL}/api${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: authenticatedHeaders(),
    body: body === undefined ? undefined : JSON.stringify(body),
    cache: "no-store",
  }).catch(() => {
    throw new PlatformError("No hay conexión con el servidor.");
  });
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 401) clearExpiredSession();
    throw new PlatformError(typeof data?.detail === "string" ? data.detail : "No se pudo completar la operación.", response.status);
  }
  return data as T;
}

const id = encodeURIComponent;
export type Decision = "approve" | "reject";

export interface CloseMonth { month: string; run_id: string; status: string }
export interface CloseRun { run_id: string; status: string; version: number; report: string }
export interface Figure {
  id: string; label: string; formula: string;
  records: Array<{ entry_id: string; date: string; amount: string; currency: string; source_ref: string }>;
}

export const closeApi = {
  months: () => request<CloseMonth[]>("/financial-close/months"),
  run: (month: string) => request(`/financial-close/${id(month)}/run`, {}),
  read: (runId: string) => request<CloseRun>(`/financial-close/runs/${id(runId)}`),
  review: (runId: string, decision: Decision, comments: string) =>
    request<CloseRun>(`/financial-close/runs/${id(runId)}/review`, { decision, comments }),
  figure: (runId: string, figure: string) => request<Figure>(`/financial-close/runs/${id(runId)}/figures/${id(figure)}`),
};

export interface Communication {
  id: string; supplier_id: string; subject: string; body: string; status: string;
  required: string[]; approved: string[]; notice: string | null; comments?: string;
}
export interface Alert { id: number; at: string; subject: string; body: string }

export const contractsApi = {
  suppliers: () => request<Array<{ id: string; name: string }>>("/supplier-contracts/suppliers"),
  ask: (question: string) => request<{ text: string }>("/supplier-contracts/ask", { question }),
  alerts: () => request<Alert[]>("/supplier-contracts/alerts"),
  runAlerts: () => request("/supplier-contracts/alerts/run", {}),
  communications: () => request<Communication[]>("/supplier-contracts/communications"),
  draft: (supplier_id: string, note: string) => request<Communication>("/supplier-contracts/communications", { supplier_id, note }),
  decide: (cid: string, decision: Decision, comments: string) =>
    request<Communication>(`/supplier-contracts/communications/${id(cid)}/decision`, { decision, comments }),
};

export interface Forecast {
  metrics: {
    rmse_usd: number; rmse_percent_of_mean_revenue: number; k2_score: number; prediction_band_coverage_percent: number;
    test_period: { from: string; to: string; months: number };
  };
  predictions: Array<{
    month: string; actual_revenue_usd: number; predicted_revenue_usd: number; prediction_p10_usd: number; prediction_p90_usd: number;
  }>;
}

export const forecastApi = { read: () => request<Forecast>("/sales-forecast") };

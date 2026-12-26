import { SESSION_TOKEN_KEY } from "@/lib/incidents";

const API_URL = process.env.NEXT_PUBLIC_PLATFORM_API_URL ?? "/platform-api";

export interface StageProgress {
  number: number;
  name: string;
  due: string;
  status: "done" | "current" | "pending";
}

export interface OnboardingSummary {
  id: string;
  name: string;
  position: string;
  department: string;
  office: string;
  manager: string;
  start_date: string;
  status: "active" | "closed";
  stage: number;
  stage_name: string;
  token: string | null;
  due: string;
  blocked: string[];
  comment: string;
  stages: StageProgress[];
}

interface Section {
  heading: string;
  text: string;
}

export interface OnboardingStep extends OnboardingSummary {
  content: Section[];
  questions: Array<{ question: string; options: string[] }>;
  review: Section[];
}

export interface QuestionReply {
  answered: boolean;
  answer: string;
  sources: string[];
}

export class OnboardingApiError extends Error {
  constructor(message: string, public readonly status?: number) {
    super(message);
  }
}

async function request<T>(path: string, body?: unknown): Promise<T> {
  const token = window.localStorage.getItem(SESSION_TOKEN_KEY);
  const response = await fetch(`${API_URL}/api/onboarding${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: body === undefined ? undefined : JSON.stringify(body),
    cache: "no-store",
  }).catch(() => {
    throw new OnboardingApiError("No hay conexión con el servidor.");
  });
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new OnboardingApiError(typeof data?.detail === "string" ? data.detail : "No se pudo completar la operación.", response.status);
  }
  return data as T;
}

/** 403 y 404 significan «esta vista no es para ti», no un fallo. */
async function optional<T>(path: string): Promise<T | null> {
  try {
    return await request<T>(path);
  } catch (error) {
    if (error instanceof OnboardingApiError && (error.status === 403 || error.status === 404)) return null;
    throw error;
  }
}

/** El agente avanza en segundo plano: espera (6 s como mucho) a que el paso deje de estar pendiente. */
async function settled(stillPending: () => Promise<boolean>): Promise<void> {
  for (let i = 0; i < 20 && (await stillPending()); i++) await new Promise((resolve) => setTimeout(resolve, 300));
}

export const onboardingApi = {
  mine: () => optional<OnboardingStep>("/me"),
  all: () => optional<OnboardingSummary[]>(""),
  pending: () => optional<OnboardingSummary[]>("/pending"),
  answer: async (token: string, answers: number[]) => {
    await request("/me/answers", { token, answers });
    await settled(async () => (await onboardingApi.mine())?.token === token);
  },
  ask: (question: string) => request<QuestionReply>("/me/questions", { question }),
  decide: async (id: string, token: string, decision: "approve" | "reject", comment: string) => {
    await request(`/${encodeURIComponent(id)}/decision`, { token, decision, comment });
    await settled(async () => !!(await onboardingApi.pending())?.some((item) => item.id === id && item.token === token));
  },
};

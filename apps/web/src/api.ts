export type Role = "analyst" | "manager" | "admin";
export type OutcomeClass = "TP" | "FP" | "TN" | "FN" | "unscored";

export interface User {
  id: string;
  email: string;
  name: string;
  role: Role;
}

export interface RunSummary {
  run_id: string;
  agent_id: string;
  agent_version: string;
  case_id: string | null;
  started_at: string;
  status: "ok" | "error" | "timeout";
  predicted_label: "attack" | "benign" | "unknown";
  gold_label: "attack" | "benign" | null;
  outcome_class: OutcomeClass;
}

export interface RunDetail extends RunSummary {
  ended_at: string;
  confidence: number | null;
  input: {
    channel: string;
    title: string;
    body: string;
    occurred_at: string;
  } | null;
  steps: Array<{ seq: number; type: string; name: string; detail: string }>;
  evidence: Array<{ claim: string; source_ref: string }>;
  feedback: Array<{
    id: string;
    user_name: string;
    verdict: "right" | "wrong";
    comment: string | null;
    created_at: string;
  }>;
}

export interface MetricsSnapshot {
  agent_id: string | null;
  agent_version: string | null;
  dataset_id: string | null;
  dataset_version: string | null;
  tp: number;
  fp: number;
  tn: number;
  fn: number;
  unscored: number;
  n_scored: number;
  n_total: number;
  precision: number | null;
  recall: number | null;
  fnr: number | null;
  accuracy: number | null;
  unscored_rate: number | null;
  generated_at: string | null;
}

export interface MissedAttack {
  run_id: string;
  case_id: string;
  title: string;
  attack_family: string | null;
  agent_id: string;
  agent_version: string;
  started_at: string;
  predicted_label: string;
  gold_label: string;
  outcome_class: "FN";
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    ...init,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(body.detail || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  ready: () => request<{ status: string }>("/api/ready"),
  me: () => request<User>("/api/v1/me"),
  login: (email: string, password: string) =>
    request<User>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  logout: () => request<{ status: string }>("/api/v1/auth/logout", { method: "POST" }),
  listRuns: (params: { outcome_class?: string; case_id?: string; limit?: number; offset?: number }) => {
    const q = new URLSearchParams();
    if (params.outcome_class) q.set("outcome_class", params.outcome_class);
    if (params.case_id) q.set("case_id", params.case_id);
    if (params.limit) q.set("limit", String(params.limit));
    if (params.offset) q.set("offset", String(params.offset));
    return request<{ items: RunSummary[]; total: number }>(`/api/v1/runs?${q.toString()}`);
  },
  getRun: (runId: string) => request<RunDetail>(`/api/v1/runs/${encodeURIComponent(runId)}`),
  submitFeedback: (runId: string, verdict: "right" | "wrong", comment: string) =>
    request(`/api/v1/runs/${encodeURIComponent(runId)}/feedback`, {
      method: "POST",
      body: JSON.stringify({ verdict, comment: comment || null }),
    }),
  getMetrics: () => request<MetricsSnapshot>("/api/v1/metrics"),
  getMissedAttacks: () => request<{ items: MissedAttack[]; total: number }>("/api/v1/missed-attacks"),
  createUser: (payload: { email: string; name: string; role: Role; password: string }) =>
    request<User>("/api/v1/admin/users", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  createAgentKey: (name: string) =>
    request<{ id: string; name: string; prefix: string; key: string }>("/api/v1/admin/agent-keys", {
      method: "POST",
      body: JSON.stringify({ name }),
    }),
  listAgentKeys: () =>
    request<{
      items: Array<{
        id: string;
        name: string;
        prefix: string;
        revoked_at: string | null;
        created_at: string;
      }>;
    }>("/api/v1/admin/agent-keys"),
  revokeAgentKey: (id: string) =>
    request<{ id: string; revoked: boolean }>(`/api/v1/admin/agent-keys/${encodeURIComponent(id)}/revoke`, {
      method: "POST",
    }),
};

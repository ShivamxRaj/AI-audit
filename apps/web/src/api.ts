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

export interface DatasetItem {
  id: string;
  name: string;
  dataset_version: string;
  is_default: boolean;
  case_count: number;
  created_at: string;
}

export interface AIProviderItem {
  id: string;
  name: string;
  provider: "deepseek" | "openai" | "custom_https";
  model: string;
  endpoint_url: string;
  key_prefix: string;
  created_at: string;
}

export interface JobEstimate {
  dataset_id: string;
  dataset_name: string;
  case_count: number;
  provider_count: number;
  estimated_calls: number;
  within_limit: boolean;
}

export interface TestJobItem {
  id: string;
  dataset_id: string;
  provider_ids: string[];
  status: "queued" | "running" | "completed" | "failed";
  total_calls: number;
  completed_calls: number;
  failed_calls: number;
  error_message: string | null;
  created_at: string;
}

export interface CompareResult {
  dataset_id: string;
  shared_cases: number;
  agent_a: {
    id: string;
    metrics: {
      tp: number;
      fp: number;
      tn: number;
      fn: number;
      unscored: number;
      n_scored: number;
      n_total: number;
      recall: number | null;
      precision: number | null;
      accuracy: number | null;
    };
  };
  agent_b: {
    id: string;
    metrics: {
      tp: number;
      fp: number;
      tn: number;
      fn: number;
      unscored: number;
      n_scored: number;
      n_total: number;
      recall: number | null;
      precision: number | null;
      accuracy: number | null;
    };
  };
  disagreements: Array<{
    case_id: string;
    title: string;
    gold_label: string;
    agent_a_prediction: string;
    agent_a_outcome: OutcomeClass;
    agent_b_prediction: string;
    agent_b_outcome: OutcomeClass;
  }>;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const isFormData = init?.body instanceof FormData;
  const headers: Record<string, string> = isFormData ? {} : { "Content-Type": "application/json" };
  const res = await fetch(path, {
    credentials: "include",
    ...init,
    headers: {
      ...headers,
      ...((init?.headers as Record<string, string> | undefined) ?? {}),
    },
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
  signup: (payload: { enterprise_name: string; name: string; email: string; password: string }) =>
    request<{
      enterprise_id: string;
      user_id: string;
      email: string;
      email_verified: boolean;
      verification_token_dev_only: string | null;
    }>("/api/v1/auth/signup", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  verifyEmail: (token: string) =>
    request<{ verified: boolean; email: string }>("/api/v1/auth/verify-email", {
      method: "POST",
      body: JSON.stringify({ token }),
    }),
  resendVerification: (email: string) =>
    request<{
      sent: boolean;
      email_sent?: boolean;
      already_verified?: boolean;
      expires_in_minutes?: number;
      verification_token_dev_only?: string | null;
      message?: string;
    }>("/api/v1/auth/resend-verification", {
      method: "POST",
      body: JSON.stringify({ email }),
    }),
  forgotPassword: (email: string) =>
    request<{
      sent: boolean;
      email_sent?: boolean;
      expires_in_minutes?: number;
      message?: string;
      reset_token_dev_only?: string | null;
    }>("/api/v1/auth/forgot-password", {
      method: "POST",
      body: JSON.stringify({ email }),
    }),
  resetPassword: (token: string, new_password: string) =>
    request<{ reset: boolean; email: string }>("/api/v1/auth/reset-password", {
      method: "POST",
      body: JSON.stringify({ token, new_password }),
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
  listDatasets: () => request<{ items: DatasetItem[] }>("/api/v1/datasets"),
  uploadDataset: (name: string, file: File) => {
    const form = new FormData();
    form.append("name", name);
    form.append("file", file);
    return request<{ id: string; name: string; case_count: number; dataset_version: string }>(
      "/api/v1/datasets/upload",
      { method: "POST", body: form },
    );
  },
  deleteDataset: (id: string) =>
    request<{ deleted: boolean; id: string }>(`/api/v1/datasets/${encodeURIComponent(id)}`, {
      method: "DELETE",
    }),
  listAIProviders: () => request<{ items: AIProviderItem[] }>("/api/v1/ai-providers"),
  createAIProvider: (payload: {
    name: string;
    provider: "deepseek" | "openai" | "custom_https";
    model: string;
    endpoint_url: string;
    api_key: string;
  }) =>
    request<AIProviderItem>("/api/v1/ai-providers", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteAIProvider: (id: string) =>
    request<{ deleted: boolean; id: string }>(`/api/v1/ai-providers/${encodeURIComponent(id)}`, {
      method: "DELETE",
    }),
  estimateJob: (dataset_id: string, provider_ids: string[]) =>
    request<JobEstimate>("/api/v1/jobs/estimate", {
      method: "POST",
      body: JSON.stringify({ dataset_id, provider_ids }),
    }),
  createJob: (dataset_id: string, provider_ids: string[]) =>
    request<{ id: string; status: string; dataset_id: string; estimated_calls: number }>("/api/v1/jobs", {
      method: "POST",
      body: JSON.stringify({ dataset_id, provider_ids }),
    }),
  listJobs: () => request<{ items: TestJobItem[] }>("/api/v1/jobs"),
  compareAgents: (dataset_id: string, agent_a: string, agent_b: string) => {
    const q = new URLSearchParams({ dataset_id, agent_a, agent_b });
    return request<CompareResult>(`/api/v1/compare?${q.toString()}`);
  },
};

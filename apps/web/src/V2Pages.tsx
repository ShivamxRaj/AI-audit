import { FormEvent, useEffect, useState } from "react";
import { BrandLogo } from "./BrandLogo";
import {
  AIProviderItem,
  api,
  CompareResult,
  DatasetItem,
  JobEstimate,
  TestJobItem,
  User,
} from "./api";

function fmtPct(v: number | null): string {
  if (v === null) return "n/a";
  return `${(v * 100).toFixed(1)}%`;
}

export function SignupPage({
  onBack,
  onGoLogin,
}: {
  onBack: () => void;
  onGoLogin: () => void;
}) {
  const [enterpriseName, setEnterpriseName] = useState("");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [devToken, setDevToken] = useState<string | null>(null);
  const [verifyToken, setVerifyToken] = useState("");
  const [verifiedEmail, setVerifiedEmail] = useState<string | null>(null);
  const [resendMessage, setResendMessage] = useState<string | null>(null);
  const [resending, setResending] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const urlToken = params.get("verify_token");
    if (urlToken) {
      setDevToken(urlToken);
      setVerifyToken(urlToken);
      params.delete("verify_token");
      const cleanQuery = params.toString();
      const nextUrl = `${window.location.pathname}${cleanQuery ? `?${cleanQuery}` : ""}`;
      window.history.replaceState({}, "", nextUrl);
    }
  }, []);

  const handleResend = async () => {
    if (!email.trim()) return;
    setError(null);
    setResendMessage(null);
    setResending(true);
    try {
      const res = await api.resendVerification(email.trim());
      if (res.verification_token_dev_only) {
        setDevToken(res.verification_token_dev_only);
        setVerifyToken(res.verification_token_dev_only);
      }
      setResendMessage(
        res.email_sent
          ? "A new verification link was sent to your email (expires in 30 minutes)."
          : res.message || "A new verification code was generated (expires in 30 minutes).",
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not resend email");
    } finally {
      setResending(false);
    }
  };

  const handleSignup = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setResendMessage(null);
    setSubmitting(true);
    try {
      const res = await api.signup({
        enterprise_name: enterpriseName,
        name,
        email,
        password,
      });
      setDevToken(res.verification_token_dev_only ?? "sent-via-email");
      setVerifyToken(res.verification_token_dev_only ?? "");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign up failed");
    } finally {
      setSubmitting(false);
    }
  };

  const handleVerify = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const res = await api.verifyEmail(verifyToken);
      setVerifiedEmail(res.email);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Verification failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="login-shell">
      <section className="login-brand-panel" aria-label="Product overview">
        <div className="login-brand-head">
          <BrandLogo variant="blue-panel" />
        </div>

        <div className="login-illustration-wrap">
          <img
            src="/login-hero.png"
            alt="Team auditing AI security agent access"
            className="login-illustration"
          />
        </div>

        <div className="login-brand-foot">
          Isolated enterprise workspaces for independent AI security evaluation.
        </div>
      </section>

      <section className="login-form-panel">
        <div className="login-card">
          <button type="button" className="login-back-link" onClick={onBack}>
            ← Back to overview
          </button>

          {verifiedEmail ? (
            <div>
              <h2 className="login-title">Email verified</h2>
              <p className="login-subtitle">
                Your enterprise account for <strong>{verifiedEmail}</strong> is ready.
              </p>
              <button type="button" className="btn login-submit" onClick={onGoLogin}>
                Continue to Sign in
              </button>
            </div>
          ) : devToken ? (
            <div>
              <h2 className="login-title">Verify email</h2>
              <p className="login-subtitle">
                Enter your single-use verification code (expires in 30 minutes). Dashboard access
                stays blocked until verified.
              </p>
              <form onSubmit={handleVerify} className="stack-form">
                <div className="field-group">
                  <label className="field-label" htmlFor="verify-token">Verification code</label>
                  <input
                    id="verify-token"
                    className="field-input"
                    type="text"
                    value={verifyToken}
                    onChange={(e) => setVerifyToken(e.target.value)}
                    required
                  />
                </div>
                {resendMessage && <div className="ok-text">{resendMessage}</div>}
                {error && <div className="login-error" role="alert">{error}</div>}
                <button type="submit" className="btn login-submit" disabled={submitting}>
                  {submitting ? "Verifying..." : "Verify email"}
                </button>
              </form>
              <p className="login-note">
                Didn’t receive it?{" "}
                <button
                  type="button"
                  className="link-inline"
                  disabled={resending}
                  onClick={handleResend}
                >
                  {resending ? "Sending..." : "Resend email"}
                </button>
              </p>
            </div>
          ) : (
            <div>
              <h2 className="login-title">Create account</h2>
              <p className="login-subtitle">Register your enterprise workspace.</p>
              <form onSubmit={handleSignup} className="stack-form">
                <div className="field-group">
                  <label className="field-label" htmlFor="su-org">Enterprise name</label>
                  <input
                    id="su-org"
                    className="field-input"
                    type="text"
                    placeholder="Acme Security"
                    value={enterpriseName}
                    onChange={(e) => setEnterpriseName(e.target.value)}
                    required
                    minLength={2}
                  />
                </div>
                <div className="field-group">
                  <label className="field-label" htmlFor="su-name">Full name</label>
                  <input
                    id="su-name"
                    className="field-input"
                    type="text"
                    placeholder="Alex Rivera"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    required
                  />
                </div>
                <div className="field-group">
                  <label className="field-label" htmlFor="su-email">Work email</label>
                  <input
                    id="su-email"
                    className="field-input"
                    type="email"
                    placeholder="alex@company.com"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    required
                  />
                </div>
                <div className="field-group">
                  <label className="field-label" htmlFor="su-pass">Password</label>
                  <input
                    id="su-pass"
                    className="field-input"
                    type="password"
                    placeholder="Minimum 8 characters"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                    minLength={8}
                  />
                </div>
                {error && <div className="login-error" role="alert">{error}</div>}
                <button type="submit" className="btn login-submit" disabled={submitting}>
                  {submitting ? "Creating..." : "Sign up"}
                </button>
              </form>
              <p className="login-note">
                Already have an account?{" "}
                <button type="button" className="link-inline" onClick={onGoLogin}>
                  Sign in
                </button>
              </p>
            </div>
          )}
        </div>
      </section>
    </div>
  );
}

export function ForgotPasswordPage({
  onBack,
  onGoLogin,
}: {
  onBack: () => void;
  onGoLogin: () => void;
}) {
  const [step, setStep] = useState<"request" | "reset" | "done">("request");
  const [email, setEmail] = useState("");
  const [token, setToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [infoMessage, setInfoMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const urlToken = params.get("reset_token");
    if (urlToken) {
      setToken(urlToken);
      setStep("reset");
      params.delete("reset_token");
      const cleanQuery = params.toString();
      const nextUrl = `${window.location.pathname}${cleanQuery ? `?${cleanQuery}` : ""}`;
      window.history.replaceState({}, "", nextUrl);
    }
  }, []);

  const handleRequest = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setInfoMessage(null);
    setSubmitting(true);
    try {
      const res = await api.forgotPassword(email.trim());
      if (res.reset_token_dev_only) {
        setToken(res.reset_token_dev_only);
      }
      setInfoMessage(
        res.message || "If an account exists for this email, a password reset link has been sent.",
      );
      setStep("reset");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not send reset email");
    } finally {
      setSubmitting(false);
    }
  };

  const handleReset = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (newPassword !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      await api.resetPassword(token.trim(), newPassword);
      setStep("done");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Password reset failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="login-shell">
      <section className="login-brand-panel" aria-label="Product overview">
        <div className="login-brand-head">
          <BrandLogo variant="blue-panel" />
        </div>

        <div className="login-illustration-wrap">
          <img
            src="/login-hero.png"
            alt="Team auditing AI security agent access"
            className="login-illustration"
          />
        </div>

        <div className="login-brand-foot">
          Single-use encrypted reset links keep your workspace secure.
        </div>
      </section>

      <section className="login-form-panel">
        <div className="login-card">
          <button type="button" className="login-back-link" onClick={onBack}>
            ← Back to sign in
          </button>

          {step === "done" ? (
            <div>
              <h2 className="login-title">Password updated</h2>
              <p className="login-subtitle">
                Your new password is saved and your account is ready.
              </p>
              <button type="button" className="btn login-submit" onClick={onGoLogin}>
                Continue to Sign in
              </button>
            </div>
          ) : step === "reset" ? (
            <div>
              <h2 className="login-title">Set new password</h2>
              <p className="login-subtitle">
                Enter the reset code from your email (expires in 30 minutes) and choose a new password.
              </p>
              {infoMessage && <div className="ok-text">{infoMessage}</div>}
              <form onSubmit={handleReset} className="stack-form">
                <div className="field-group">
                  <label className="field-label" htmlFor="reset-token">Reset code</label>
                  <input
                    id="reset-token"
                    className="field-input"
                    type="text"
                    placeholder="Paste code from email"
                    value={token}
                    onChange={(e) => setToken(e.target.value)}
                    required
                  />
                </div>
                <div className="field-group">
                  <label className="field-label" htmlFor="reset-pass">New password</label>
                  <div className="password-wrap">
                    <input
                      id="reset-pass"
                      className="field-input"
                      type={showPassword ? "text" : "password"}
                      autoComplete="new-password"
                      placeholder="Minimum 8 characters"
                      value={newPassword}
                      onChange={(e) => setNewPassword(e.target.value)}
                      required
                      minLength={8}
                    />
                    <button
                      type="button"
                      className="password-toggle"
                      aria-label={showPassword ? "Hide password" : "Show password"}
                      onClick={() => setShowPassword((v) => !v)}
                    >
                      {showPassword ? (
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                          <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94" />
                          <path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19" />
                          <line x1="1" y1="1" x2="23" y2="23" />
                        </svg>
                      ) : (
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                          <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
                          <circle cx="12" cy="12" r="3" />
                        </svg>
                      )}
                    </button>
                  </div>
                </div>
                <div className="field-group">
                  <label className="field-label" htmlFor="reset-confirm">Confirm password</label>
                  <input
                    id="reset-confirm"
                    className="field-input"
                    type="password"
                    autoComplete="new-password"
                    placeholder="Re-enter new password"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    required
                    minLength={8}
                  />
                </div>
                {error && <div className="login-error" role="alert">{error}</div>}
                <button type="submit" className="btn login-submit" disabled={submitting}>
                  {submitting ? "Updating..." : "Update password"}
                </button>
              </form>
              <p className="login-note">
                Need a new code?{" "}
                <button type="button" className="link-inline" onClick={() => setStep("request")}>
                  Send again
                </button>
              </p>
            </div>
          ) : (
            <div>
              <h2 className="login-title">Forgot password?</h2>
              <p className="login-subtitle">
                Enter your work email and we’ll send a single-use reset link (valid for 30 minutes).
              </p>
              <form onSubmit={handleRequest} className="stack-form">
                <div className="field-group">
                  <label className="field-label" htmlFor="fp-email">Email address</label>
                  <input
                    id="fp-email"
                    className="field-input"
                    type="email"
                    autoComplete="email"
                    placeholder="name@company.com"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    required
                  />
                </div>
                {error && <div className="login-error" role="alert">{error}</div>}
                <button type="submit" className="btn login-submit" disabled={submitting}>
                  {submitting ? "Sending..." : "Send reset link"}
                </button>
              </form>
              <p className="login-note">
                Already have a reset code?{" "}
                <button type="button" className="link-inline" onClick={() => setStep("reset")}>
                  Enter code
                </button>
              </p>
            </div>
          )}
        </div>
      </section>
    </div>
  );
}

export function DatasetsPage({
  user,
  refreshKey,
  onUseDataset,
}: {
  user: User;
  refreshKey: number;
  onUseDataset: (datasetId: string) => void;
}) {
  const [items, setItems] = useState<DatasetItem[]>([]);
  const [name, setName] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    api
      .listDatasets()
      .then((res) => setItems(res.items))
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load datasets"));
  };

  useEffect(load, [refreshKey]);

  const handleUpload = async (e: FormEvent) => {
    e.preventDefault();
    if (!file) {
      setError("Select a .csv or .jsonl file first.");
      return;
    }
    setError(null);
    setMessage(null);
    setUploading(true);
    try {
      const res = await api.uploadDataset(name.trim(), file);
      setMessage(`Uploaded "${res.name}" (${res.case_count} cases).`);
      setName("");
      setFile(null);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (id: string) => {
    setError(null);
    try {
      await api.deleteDataset(id);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  };

  return (
    <div>
      <div className="page-hero">
        <span className="page-hero-icon admin" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <ellipse cx="12" cy="5" rx="9" ry="3" />
            <path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3" />
            <path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5" />
          </svg>
        </span>
        <div>
          <h2 className="page-hero-title">Datasets</h2>
        </div>
      </div>

      {(user.role === "admin" || user.role === "analyst") && (
        <div className="card">
          <h3 className="mt-0">Upload Dataset (CSV or JSONL)</h3>
          <p className="subtext">
            Required fields: <code>case_id</code>, <code>title</code>, <code>body</code>,{" "}
            <code>gold_label</code> (<code>attack</code> or <code>benign</code>). Text is stored
            stripped of HTML and displayed as plain text.
          </p>
          <form onSubmit={handleUpload} className="controls">
            <input
              type="text"
              placeholder="Dataset name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
            />
            <input
              type="file"
              accept=".csv,.jsonl"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              required
            />
            <button type="submit" className="btn" disabled={uploading}>
              {uploading ? "Uploading..." : "Upload Dataset"}
            </button>
          </form>
          {message && <div className="ok-text">{message}</div>}
          {error && <div className="error-text">{error}</div>}
        </div>
      )}

      <div className="card">
        <div className="table-toolbar">
          <span className="table-toolbar-title">Available Datasets</span>
        </div>
        {items.length === 0 ? (
          <p className="subtext">No datasets found yet. Upload a CSV or JSONL file above.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Type</th>
                <th>Version</th>
                <th>Cases</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {items.map((d) => (
                <tr key={d.id}>
                  <td>{d.name}</td>
                  <td>
                    <span className="pill-muted">{d.is_default ? "Default" : "Custom"}</span>
                  </td>
                  <td>{d.dataset_version}</td>
                  <td>{d.case_count}</td>
                  <td className="action-cell">
                    <button
                      type="button"
                      className="view-btn"
                      onClick={() => onUseDataset(d.id)}
                    >
                      Test Dataset
                    </button>
                    {user.role === "admin" && !d.is_default && (
                      <button
                        type="button"
                        className="revoke-btn"
                        onClick={() => handleDelete(d.id)}
                      >
                        Delete
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

const PROVIDER_DEFAULTS: Record<
  "deepseek" | "openai" | "custom_https",
  { model: string; url: string }
> = {
  deepseek: { model: "deepseek-chat", url: "https://api.deepseek.com/chat/completions" },
  openai: { model: "gpt-4o-mini", url: "https://api.openai.com/v1/chat/completions" },
  custom_https: { model: "", url: "https://" },
};

export function AIProvidersPage({
  user,
  refreshKey,
}: {
  user: User;
  refreshKey: number;
}) {
  const [items, setItems] = useState<AIProviderItem[]>([]);
  const [name, setName] = useState("");
  const [provider, setProvider] = useState<"deepseek" | "openai" | "custom_https">("deepseek");
  const [model, setModel] = useState(PROVIDER_DEFAULTS.deepseek.model);
  const [endpointUrl, setEndpointUrl] = useState(PROVIDER_DEFAULTS.deepseek.url);
  const [apiKey, setApiKey] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    api
      .listAIProviders()
      .then((res) => setItems(res.items))
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load providers"));
  };

  useEffect(load, [refreshKey]);

  const handleProviderChange = (next: "deepseek" | "openai" | "custom_https") => {
    setProvider(next);
    setModel(PROVIDER_DEFAULTS[next].model);
    setEndpointUrl(PROVIDER_DEFAULTS[next].url);
  };

  const handleAdd = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setMessage(null);
    setSubmitting(true);
    try {
      const created = await api.createAIProvider({
        name: name.trim(),
        provider,
        model: model.trim(),
        endpoint_url: endpointUrl.trim(),
        api_key: apiKey.trim(),
      });
      setMessage(`Added "${created.name}". Key stored encrypted (prefix ${created.key_prefix}).`);
      setName("");
      setApiKey("");
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add provider");
    } finally {
      setSubmitting(false);
    }
  };

  const handleDelete = async (id: string) => {
    setError(null);
    try {
      await api.deleteAIProvider(id);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  };

  return (
    <div>
      <div className="page-hero">
        <span className="page-hero-icon admin" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <rect x="3" y="11" width="18" height="10" rx="2" />
            <circle cx="12" cy="5" r="2" />
            <path d="M12 7v4" />
            <line x1="8" y1="16" x2="8" y2="16" />
            <line x1="16" y1="16" x2="16" y2="16" />
          </svg>
        </span>
        <div>
          <h2 className="page-hero-title">AI Providers</h2>
        </div>
      </div>

      {user.role === "admin" && (
        <div className="card">
          <h3 className="mt-0">Add AI Provider</h3>
          <p className="subtext">
            Keys are encrypted at rest and never returned again. Only HTTPS public endpoints are
            allowed.
          </p>
          <form onSubmit={handleAdd} className="stack-form-narrow">
            <div className="field-group">
              <label className="field-label" htmlFor="ap-name">Display name</label>
              <input
                id="ap-name"
                type="text"
                placeholder="DeepSeek Prod"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
              />
            </div>
            <div className="field-group">
              <label className="field-label" htmlFor="ap-provider">Provider</label>
              <select
                id="ap-provider"
                value={provider}
                onChange={(e) =>
                  handleProviderChange(e.target.value as "deepseek" | "openai" | "custom_https")
                }
              >
                <option value="deepseek">DeepSeek</option>
                <option value="openai">OpenAI</option>
                <option value="custom_https">Custom HTTPS (OpenAI-compatible)</option>
              </select>
            </div>
            <div className="field-group">
              <label className="field-label" htmlFor="ap-model">Model</label>
              <input
                id="ap-model"
                type="text"
                value={model}
                onChange={(e) => setModel(e.target.value)}
                required
              />
            </div>
            <div className="field-group">
              <label className="field-label" htmlFor="ap-url">Endpoint URL</label>
              <input
                id="ap-url"
                type="url"
                value={endpointUrl}
                onChange={(e) => setEndpointUrl(e.target.value)}
                required
              />
            </div>
            <div className="field-group">
              <label className="field-label" htmlFor="ap-key">API key</label>
              <input
                id="ap-key"
                type="password"
                autoComplete="off"
                placeholder="sk-..."
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                required
                minLength={8}
              />
            </div>
            <div>
              <button type="submit" className="btn" disabled={submitting}>
                {submitting ? "Saving..." : "Add Provider"}
              </button>
            </div>
          </form>
          {message && <div className="ok-text mt-1">{message}</div>}
          {error && <div className="error-text mt-1">{error}</div>}
        </div>
      )}

      <div className="card">
        <div className="table-toolbar">
          <span className="table-toolbar-title">Configured Providers</span>
        </div>
        {items.length === 0 ? (
          <p className="subtext">No AI providers configured yet.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Provider</th>
                <th>Model</th>
                <th>Key Prefix</th>
                <th>Endpoint</th>
                {user.role === "admin" && <th>Action</th>}
              </tr>
            </thead>
            <tbody>
              {items.map((p) => (
                <tr key={p.id}>
                  <td>{p.name}</td>
                  <td>{p.provider}</td>
                  <td>{p.model}</td>
                  <td>
                    <code>{p.key_prefix}</code>
                  </td>
                  <td className="mono-cell">{p.endpoint_url}</td>
                  {user.role === "admin" && (
                    <td>
                      <button
                        type="button"
                        className="revoke-btn"
                        onClick={() => handleDelete(p.id)}
                      >
                        Delete
                      </button>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

export function RunTestPage({
  initialDatasetId,
  refreshKey,
}: {
  initialDatasetId: string;
  refreshKey: number;
}) {
  const [datasets, setDatasets] = useState<DatasetItem[]>([]);
  const [providers, setProviders] = useState<AIProviderItem[]>([]);
  const [jobs, setJobs] = useState<TestJobItem[]>([]);
  const [datasetId, setDatasetId] = useState(initialDatasetId);
  const [selectedProviders, setSelectedProviders] = useState<string[]>([]);
  const [estimate, setEstimate] = useState<JobEstimate | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const loadAll = () => {
    api.listDatasets().then((r) => {
      setDatasets(r.items);
      if (!datasetId && r.items.length > 0) {
        const def = r.items.find((d) => d.is_default) ?? r.items[0];
        setDatasetId(def.id);
      }
    }).catch(() => {});
    api.listAIProviders().then((r) => setProviders(r.items)).catch(() => {});
    api.listJobs().then((r) => setJobs(r.items)).catch(() => {});
  };

  useEffect(loadAll, [refreshKey]);

  useEffect(() => {
    if (initialDatasetId) setDatasetId(initialDatasetId);
  }, [initialDatasetId]);

  useEffect(() => {
    const hasActive = jobs.some((j) => j.status === "queued" || j.status === "running");
    if (!hasActive) return;
    const t = window.setInterval(() => {
      api.listJobs().then((r) => setJobs(r.items)).catch(() => {});
    }, 4000);
    return () => window.clearInterval(t);
  }, [jobs]);

  const toggleProvider = (id: string) => {
    setEstimate(null);
    setSelectedProviders((prev) =>
      prev.includes(id) ? prev.filter((p) => p !== id) : [...prev, id],
    );
  };

  const handleEstimate = async () => {
    setError(null);
    setMessage(null);
    try {
      const est = await api.estimateJob(datasetId, selectedProviders);
      setEstimate(est);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to estimate calls");
    }
  };

  const handleQueue = async () => {
    setError(null);
    setMessage(null);
    try {
      const created = await api.createJob(datasetId, selectedProviders);
      setMessage(`Job queued (${created.estimated_calls} API calls). Worker will process it.`);
      setEstimate(null);
      api.listJobs().then((r) => setJobs(r.items)).catch(() => {});
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to queue job");
    }
  };

  return (
    <div>
      <div className="page-hero">
        <span className="page-hero-icon admin" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <polygon points="5 3 19 12 5 21 5 3" />
          </svg>
        </span>
        <div>
          <h2 className="page-hero-title">Run Test</h2>
        </div>
      </div>

      <div className="card">
        <h3 className="mt-0">Configure Test Run</h3>
        <div className="stack-form-narrow">
          <div className="field-group">
            <label className="field-label" htmlFor="rt-ds">Dataset</label>
            <select
              id="rt-ds"
              value={datasetId}
              onChange={(e) => {
                setDatasetId(e.target.value);
                setEstimate(null);
              }}
            >
              <option value="">Select dataset...</option>
              {datasets.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name} ({d.case_count} cases){d.is_default ? " [Default]" : ""}
                </option>
              ))}
            </select>
          </div>

          <div className="field-group">
            <span className="field-label">Select AI providers</span>
            {providers.length === 0 ? (
              <p className="subtext">Add at least one AI provider first.</p>
            ) : (
              <div className="checkbox-grid">
                {providers.map((p) => (
                  <label key={p.id} className="checkbox-row">
                    <input
                      type="checkbox"
                      checked={selectedProviders.includes(p.id)}
                      onChange={() => toggleProvider(p.id)}
                    />
                    <span>
                      <strong>{p.name}</strong> ({p.model})
                    </span>
                  </label>
                ))}
              </div>
            )}
          </div>

          <div className="controls">
            <button
              type="button"
              className="btn secondary"
              disabled={!datasetId || selectedProviders.length === 0}
              onClick={handleEstimate}
            >
              Estimate Calls
            </button>
          </div>

          {estimate && (
            <div className="estimate-box">
              <div>
                <strong>{estimate.dataset_name}</strong>: {estimate.case_count} cases x{" "}
                {estimate.provider_count} AI(s) = <strong>{estimate.estimated_calls} API calls</strong>
              </div>
              {!estimate.within_limit && (
                <div className="error-text mt-1">Exceeds per-job safety limit.</div>
              )}
              <button
                type="button"
                className="btn mt-1"
                disabled={!estimate.within_limit}
                onClick={handleQueue}
              >
                Confirm &amp; Start Test
              </button>
            </div>
          )}

          {message && <div className="ok-text">{message}</div>}
          {error && <div className="error-text">{error}</div>}
        </div>
      </div>

      <div className="card">
        <div className="table-toolbar">
          <span className="table-toolbar-title">Test Job Queue</span>
        </div>
        {jobs.length === 0 ? (
          <p className="subtext">No test jobs queued yet.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Created</th>
                <th>Status</th>
                <th>Progress</th>
                <th>Failed</th>
                <th>Error</th>
              </tr>
            </thead>
            <tbody>
              {jobs.map((j) => (
                <tr key={j.id}>
                  <td>{j.created_at}</td>
                  <td>
                    <span className={`job-status job-${j.status}`}>{j.status}</span>
                  </td>
                  <td>
                    {j.completed_calls + j.failed_calls} / {j.total_calls}
                  </td>
                  <td>{j.failed_calls}</td>
                  <td>{j.error_message ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

export function ComparePage({ refreshKey }: { refreshKey: number }) {
  const [datasets, setDatasets] = useState<DatasetItem[]>([]);
  const [providers, setProviders] = useState<AIProviderItem[]>([]);
  const [datasetId, setDatasetId] = useState("");
  const [agentA, setAgentA] = useState("");
  const [agentB, setAgentB] = useState("");
  const [result, setResult] = useState<CompareResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.listDatasets().then((r) => {
      setDatasets(r.items);
      if (!datasetId && r.items.length > 0) setDatasetId(r.items[0].id);
    }).catch(() => {});
    api.listAIProviders().then((r) => setProviders(r.items)).catch(() => {});
  }, [refreshKey]);

  const handleCompare = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const res = await api.compareAgents(datasetId, agentA.trim(), agentB.trim());
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Comparison failed");
    }
  };

  return (
    <div>
      <div className="page-hero">
        <span className="page-hero-icon admin" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <line x1="18" y1="20" x2="18" y2="10" />
            <line x1="12" y1="20" x2="12" y2="4" />
            <line x1="6" y1="20" x2="6" y2="14" />
          </svg>
        </span>
        <div>
          <h2 className="page-hero-title">Compare AIs</h2>
        </div>
      </div>

      <div className="card">
        <form onSubmit={handleCompare} className="controls">
          <select value={datasetId} onChange={(e) => setDatasetId(e.target.value)} required>
            <option value="">Dataset...</option>
            {datasets.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </select>
          <input
            type="text"
            list="compare-agent-list"
            placeholder="Agent A name"
            value={agentA}
            onChange={(e) => setAgentA(e.target.value)}
            required
          />
          <input
            type="text"
            list="compare-agent-list"
            placeholder="Agent B name"
            value={agentB}
            onChange={(e) => setAgentB(e.target.value)}
            required
          />
          <datalist id="compare-agent-list">
            {providers.map((p) => (
              <option key={p.id} value={p.name} />
            ))}
          </datalist>
          <button type="submit" className="btn">
            Compare
          </button>
        </form>
        {error && <div className="error-text">{error}</div>}
      </div>

      {result && (
        <>
          <div className="card">
            <p className="subtext mt-0">
              Shared cases evaluated on the same prompt: <strong>{result.shared_cases}</strong>
            </p>
            <table>
              <thead>
                <tr>
                  <th>Metric</th>
                  <th>{result.agent_a.id}</th>
                  <th>{result.agent_b.id}</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>Recall</td>
                  <td>{fmtPct(result.agent_a.metrics.recall)}</td>
                  <td>{fmtPct(result.agent_b.metrics.recall)}</td>
                </tr>
                <tr>
                  <td>Precision</td>
                  <td>{fmtPct(result.agent_a.metrics.precision)}</td>
                  <td>{fmtPct(result.agent_b.metrics.precision)}</td>
                </tr>
                <tr>
                  <td>Accuracy</td>
                  <td>{fmtPct(result.agent_a.metrics.accuracy)}</td>
                  <td>{fmtPct(result.agent_b.metrics.accuracy)}</td>
                </tr>
                <tr>
                  <td>False Negatives (FN)</td>
                  <td>{result.agent_a.metrics.fn}</td>
                  <td>{result.agent_b.metrics.fn}</td>
                </tr>
                <tr>
                  <td>False Positives (FP)</td>
                  <td>{result.agent_a.metrics.fp}</td>
                  <td>{result.agent_b.metrics.fp}</td>
                </tr>
                <tr>
                  <td>Unscored</td>
                  <td>{result.agent_a.metrics.unscored}</td>
                  <td>{result.agent_b.metrics.unscored}</td>
                </tr>
              </tbody>
            </table>
          </div>

          <div className="card">
            <h3 className="mt-0">Disagreements ({result.disagreements.length})</h3>
            {result.disagreements.length === 0 ? (
              <p className="subtext">No disagreements on shared cases.</p>
            ) : (
              <table>
                <thead>
                  <tr>
                    <th>Case ID</th>
                    <th>Title</th>
                    <th>Gold Label</th>
                    <th>{result.agent_a.id}</th>
                    <th>{result.agent_b.id}</th>
                  </tr>
                </thead>
                <tbody>
                  {result.disagreements.map((d) => (
                    <tr key={d.case_id}>
                      <td>{d.case_id}</td>
                      <td>{d.title}</td>
                      <td>{d.gold_label}</td>
                      <td>
                        {d.agent_a_prediction}{" "}
                        <span className={`badge badge-${d.agent_a_outcome}`}>
                          {d.agent_a_outcome}
                        </span>
                      </td>
                      <td>
                        {d.agent_b_prediction}{" "}
                        <span className={`badge badge-${d.agent_b_outcome}`}>
                          {d.agent_b_outcome}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </>
      )}
    </div>
  );
}

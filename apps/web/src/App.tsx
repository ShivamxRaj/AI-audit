import { FormEvent, useEffect, useState } from "react";
import {
  api,
  MetricsSnapshot,
  MissedAttack,
  Role,
  RunDetail,
  RunSummary,
  User,
} from "./api";
import { LandingPage } from "./LandingPage";
import { BrandLogo } from "./BrandLogo";
import { NotFoundPage } from "./NotFoundPage";
import {
  AIProvidersPage,
  ComparePage,
  DatasetsPage,
  ForgotPasswordPage,
  RunTestPage,
  SignupPage,
} from "./V2Pages";

type Page =
  | "runs"
  | "detail"
  | "metrics"
  | "missed"
  | "datasets"
  | "providers"
  | "run-test"
  | "compare"
  | "admin";

const PAGE_LABELS: Record<Page, string> = {
  runs: "Run List",
  detail: "Run Detail",
  metrics: "Metrics & Scorecard",
  missed: "Missed Attacks",
  datasets: "Datasets",
  providers: "AI Providers",
  "run-test": "Run Test",
  compare: "Compare AIs",
  admin: "Admin Console",
};

function formatStatusTimestamp(date: Date): string {
  const datePart = date.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  });
  const timePart = date.toISOString().slice(11, 16);
  return `${datePart} • ${timePart} UTC`;
}

function formatPct(value: number | null): string {
  if (value === null) return "n/a";
  return `${(value * 100).toFixed(1)}%`;
}

function outcomeLabel(outcome: string): string {
  switch (outcome) {
    case "TP":
      return "Attack caught";
    case "FP":
      return "False alarm";
    case "TN":
      return "Normal activity, correctly ignored";
    case "FN":
      return "Missed attack";
    default:
      return "Could not be checked: the AI did not answer in time";
  }
}

function runSummarySentence(detail: RunDetail): string {
  if (detail.outcome_class === "TP") {
    return "The AI read the alert and correctly caught it as an attack.";
  }
  if (detail.outcome_class === "FN") {
    return "The AI read the alert, said it was normal, but it was really an attack.";
  }
  if (detail.outcome_class === "FP") {
    return "The AI read the alert and raised an alarm, but the activity was actually normal.";
  }
  if (detail.outcome_class === "TN") {
    return "The AI read the alert and correctly recognized it as normal activity.";
  }
  return "Could not be checked: the AI did not answer in time or returned an unclear response.";
}

function describeAlertPlainly(body: string): string[] {
  const notes: string[] = [];
  const ep = body.match(/Endpoint:\s*([^\s]+)\s*->\s*([^\s|]+)/i);
  if (ep) {
    const portMatch = ep[2].match(/:(\d+)$/);
    const port = portMatch ? portMatch[1] : "";
    const service =
      port === "80"
        ? " (standard website traffic)"
        : port === "443"
          ? " (secure website traffic)"
          : port === "22"
            ? " (remote login)"
            : "";
    notes.push(`A computer (${ep[1]}) contacted another computer (${ep[2]})${service}.`);
  }

  const dur = body.match(/Duration\(us\)=(\d+)/i);
  const fwd = body.match(/FwdPkts=(\d+)/i);
  const bwd = body.match(/BwdPkts=(\d+)/i);
  if (dur || fwd || bwd) {
    const secs = dur ? (Number(dur[1]) / 1_000_000).toFixed(2) : null;
    const parts: string[] = [];
    if (secs) parts.push(`lasted about ${secs} seconds`);
    if (fwd && bwd) parts.push(`sent ${fwd[1]} messages out and ${bwd[1]} back`);
    if (parts.length > 0) notes.push(`The activity ${parts.join(" and ")}.`);
  }

  const syn = body.match(/SYN=(\d+)/i);
  const rst = body.match(/RST=(\d+)/i);
  if (syn || rst) {
    const synN = syn ? Number(syn[1]) : 0;
    const rstN = rst ? Number(rst[1]) : 0;
    if (synN >= 5 || rstN >= 1) {
      notes.push(
        `It included ${synN} connection attempt(s) and ${rstN} sudden reset(s), which can happen during normal errors or during scans.`,
      );
    } else {
      notes.push("Connection signals looked quiet with no burst of repeated attempts.");
    }
  }

  if (notes.length === 0) {
    const trimmed = body.trim();
    notes.push(trimmed.length > 220 ? `${trimmed.slice(0, 220)}...` : trimmed);
  }
  return notes;
}

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [page, setPage] = useState<Page>("runs");
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [runFilterOutcome, setRunFilterOutcome] = useState<string>("");
  const [showLogoutConfirm, setShowLogoutConfirm] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [authView, setAuthView] = useState<"landing" | "login" | "signup" | "forgot">(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("reset_token")) return "forgot";
    if (params.get("verify_token")) return "signup";
    return "landing";
  });
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>("");
  const [refreshKey, setRefreshKey] = useState(0);
  const [isNotFound, setIsNotFound] = useState<boolean>(() => {
    const p = window.location.pathname;
    return p !== "/" && p !== "/index.html";
  });

  useEffect(() => {
    const onPopState = () => {
      const p = window.location.pathname;
      setIsNotFound(p !== "/" && p !== "/index.html");
    };
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  const handleGoHome = () => {
    window.history.pushState({}, "", "/");
    setIsNotFound(false);
    setAuthView("landing");
    setPage("runs");
  };
  const [lastRefresh, setLastRefresh] = useState<Date>(() => new Date());
  const [systemOnline, setSystemOnline] = useState<boolean>(true);

  useEffect(() => {
    let active = true;
    const checkHealth = () => {
      api
        .ready()
        .then(() => {
          if (active) setSystemOnline(true);
        })
        .catch(() => {
          if (active) setSystemOnline(false);
        });
    };
    checkHealth();
    const timer = window.setInterval(checkHealth, 15000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [refreshKey]);

  const handleRefresh = () => {
    setRefreshKey((k) => k + 1);
    setLastRefresh(new Date());
  };

  useEffect(() => {
    if (!showLogoutConfirm) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setShowLogoutConfirm(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [showLogoutConfirm]);

  useEffect(() => {
    api
      .me()
      .then(setUser)
      .catch(() => setUser(null))
      .finally(() => setAuthChecked(true));
  }, []);

  if (isNotFound) {
    return <NotFoundPage onGoHome={handleGoHome} />;
  }

  if (!authChecked) {
    return <div className="container">Loading...</div>;
  }

  if (!user) {
    if (authView === "landing") {
      return (
        <LandingPage
          onSignIn={() => setAuthView("login")}
          onSignUp={() => setAuthView("signup")}
        />
      );
    }
    if (authView === "signup") {
      return (
        <SignupPage
          onBack={() => setAuthView("landing")}
          onGoLogin={() => setAuthView("login")}
        />
      );
    }
    if (authView === "forgot") {
      return (
        <ForgotPasswordPage
          onBack={() => setAuthView("login")}
          onGoLogin={() => setAuthView("login")}
        />
      );
    }
    return (
      <LoginPage
        onLogin={(u) => setUser(u)}
        onBack={() => setAuthView("landing")}
        onForgotPassword={() => setAuthView("forgot")}
      />
    );
  }

  const openRun = (runId: string) => {
    setSelectedRunId(runId);
    setPage("detail");
  };

  const openFilteredRuns = (outcome: string) => {
    setRunFilterOutcome(outcome);
    setPage("runs");
  };

  const initials = user.name
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0].toUpperCase())
    .join("");

  const goToPage = (next: Page) => {
    setPage(next);
    setMobileMenuOpen(false);
  };

  return (
    <div className="app-shell">
      {mobileMenuOpen && (
        <div
          className="mobile-sidebar-backdrop"
          aria-hidden="true"
          onClick={() => setMobileMenuOpen(false)}
        />
      )}
      <aside
        className={`sidebar ${sidebarCollapsed ? "collapsed" : ""} ${mobileMenuOpen ? "mobile-open" : ""}`}
      >
        <div>
          <div className="sidebar-brand">
            {!sidebarCollapsed && <BrandLogo variant="dark" />}
            <button
              type="button"
              className="sidebar-toggle"
              aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
              title={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
              onClick={() => setSidebarCollapsed((c) => !c)}
            >
              <svg className="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                <rect x="3" y="3" width="18" height="18" rx="2" />
                <line x1="9" y1="3" x2="9" y2="21" />
              </svg>
            </button>
          </div>
          <nav className="sidebar-nav">
            <button
              className={page === "runs" ? "active" : ""}
              title="Run List"
              onClick={() => goToPage("runs")}
            >
              <svg className="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                <line x1="8" y1="6" x2="21" y2="6" />
                <line x1="8" y1="12" x2="21" y2="12" />
                <line x1="8" y1="18" x2="21" y2="18" />
                <circle cx="4" cy="6" r="1" />
                <circle cx="4" cy="12" r="1" />
                <circle cx="4" cy="18" r="1" />
              </svg>
              {!sidebarCollapsed && <span>Run List</span>}
            </button>
            <button
              className={page === "metrics" ? "active" : ""}
              title="Metrics"
              onClick={() => goToPage("metrics")}
            >
              <svg className="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                <line x1="18" y1="20" x2="18" y2="10" />
                <line x1="12" y1="20" x2="12" y2="4" />
                <line x1="6" y1="20" x2="6" y2="14" />
              </svg>
              {!sidebarCollapsed && <span>Metrics</span>}
            </button>
            <button
              className={page === "missed" ? "active" : ""}
              title="Missed Attacks"
              onClick={() => goToPage("missed")}
            >
              <svg className="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                <path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" />
                <line x1="12" y1="9" x2="12" y2="13" />
                <line x1="12" y1="17" x2="12.01" y2="17" />
              </svg>
              {!sidebarCollapsed && <span>Missed Attacks</span>}
            </button>
            <button
              className={page === "datasets" ? "active" : ""}
              title="Datasets"
              onClick={() => goToPage("datasets")}
            >
              <svg className="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                <ellipse cx="12" cy="5" rx="9" ry="3" />
                <path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3" />
                <path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5" />
              </svg>
              {!sidebarCollapsed && <span>Datasets</span>}
            </button>
            <button
              className={page === "providers" ? "active" : ""}
              title="AI Providers"
              onClick={() => goToPage("providers")}
            >
              <svg className="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                <rect x="3" y="11" width="18" height="10" rx="2" />
                <circle cx="12" cy="5" r="2" />
                <path d="M12 7v4" />
              </svg>
              {!sidebarCollapsed && <span>AI Providers</span>}
            </button>
            <button
              className={page === "run-test" ? "active" : ""}
              title="Run Test"
              onClick={() => goToPage("run-test")}
            >
              <svg className="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                <polygon points="5 3 19 12 5 21 5 3" />
              </svg>
              {!sidebarCollapsed && <span>Run Test</span>}
            </button>
            <button
              className={page === "compare" ? "active" : ""}
              title="Compare AIs"
              onClick={() => goToPage("compare")}
            >
              <svg className="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                <path d="M18 20V10" />
                <path d="M12 20V4" />
                <path d="M6 20v-6" />
              </svg>
              {!sidebarCollapsed && <span>Compare AIs</span>}
            </button>
            {user.role === "admin" && (
              <button
                className={page === "admin" ? "active" : ""}
                title="Admin"
                onClick={() => goToPage("admin")}
              >
                <svg className="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                  <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
                </svg>
                {!sidebarCollapsed && <span>Admin</span>}
              </button>
            )}
          </nav>
        </div>

        <div className="sidebar-footer">
          {sidebarCollapsed ? (
            <div
              className="status-card-dot-only"
              title={`${systemOnline ? "System Online" : "System Offline"} — ${formatStatusTimestamp(lastRefresh)}`}
            >
              <span className={`status-dot ${systemOnline ? "" : "offline"}`} />
            </div>
          ) : (
            <div className={`status-card ${systemOnline ? "" : "offline"}`}>
              <div>
                <div className="status-head">
                  <span className={`status-text ${systemOnline ? "" : "offline"}`}>
                    {systemOnline ? "System Online" : "System Offline"}
                  </span>
                </div>
                <div className="status-meta">Last Updated:</div>
                <div className="status-meta">{formatStatusTimestamp(lastRefresh)}</div>
              </div>
              <svg
                className={`pulse-svg ${systemOnline ? "" : "offline"}`}
                viewBox="0 0 36 22"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <path d="M1 12h7l3-4 4 9 4-14 3 12 3-3h10" />
              </svg>
            </div>
          )}
          {sidebarCollapsed ? (
            <div className="collapsed-footer-actions">
              <div className="user-avatar" title={`${user.name} (${user.role})`}>
                {initials}
              </div>
              <button
                type="button"
                className="logout-icon-btn"
                title="Logout"
                aria-label="Logout"
                onClick={() => setShowLogoutConfirm(true)}
              >
                <svg className="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                  <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
                  <polyline points="16 17 21 12 16 7" />
                  <line x1="21" y1="12" x2="9" y2="12" />
                </svg>
              </button>
            </div>
          ) : (
            <div className="user-card">
              <div className="user-card-info">
                <div className="user-name">{user.name}</div>
                <div className="user-meta">{user.role}</div>
              </div>
              <button
                type="button"
                className="logout-icon-btn"
                title="Logout"
                aria-label="Logout"
                onClick={() => setShowLogoutConfirm(true)}
              >
                <svg className="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                  <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
                  <polyline points="16 17 21 12 16 7" />
                  <line x1="21" y1="12" x2="9" y2="12" />
                </svg>
              </button>
            </div>
          )}
        </div>
      </aside>

      <main className="main-content">
        <div className="content-navbar">
          <div className="navbar-left-group">
            <button
              type="button"
              className="mobile-menu-btn"
              aria-label={mobileMenuOpen ? "Close menu" : "Open menu"}
              onClick={() => setMobileMenuOpen((v) => !v)}
            >
              <svg className="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
                <line x1="3" y1="6" x2="21" y2="6" />
                <line x1="3" y1="12" x2="21" y2="12" />
                <line x1="3" y1="18" x2="21" y2="18" />
              </svg>
            </button>
            <span className="content-navbar-title">{page === "runs" ? "" : PAGE_LABELS[page]}</span>
          </div>
          <div className="refresh-group">
            <button type="button" className="refresh-btn" onClick={handleRefresh}>
              ↻ Refresh
            </button>
          </div>
        </div>
        <div className="container">
          {page === "runs" && (
            <RunListPage
              outcomeClass={runFilterOutcome}
              onOutcomeChange={setRunFilterOutcome}
              onOpenRun={openRun}
              onGoDatasets={() => setPage("datasets")}
              onGoProviders={() => setPage("providers")}
              refreshKey={refreshKey}
            />
          )}
          {page === "detail" && selectedRunId && (
            <RunDetailPage
              runId={selectedRunId}
              onBack={() => setPage("runs")}
              refreshKey={refreshKey}
            />
          )}
          {page === "metrics" && (
            <MetricsPage
              onDrillDown={openFilteredRuns}
              onGoDatasets={() => setPage("datasets")}
              onGoProviders={() => setPage("providers")}
              refreshKey={refreshKey}
            />
          )}
          {page === "missed" && <MissedAttacksPage onOpenRun={openRun} refreshKey={refreshKey} />}
          {page === "datasets" && (
            <DatasetsPage
              user={user}
              refreshKey={refreshKey}
              onUseDataset={(dsId) => {
                setSelectedDatasetId(dsId);
                setPage("run-test");
              }}
            />
          )}
          {page === "providers" && <AIProvidersPage user={user} refreshKey={refreshKey} />}
          {page === "run-test" && (
            <RunTestPage initialDatasetId={selectedDatasetId} refreshKey={refreshKey} />
          )}
          {page === "compare" && <ComparePage refreshKey={refreshKey} />}
          {page === "admin" && user.role === "admin" && <AdminPage refreshKey={refreshKey} />}
        </div>
      </main>

      {showLogoutConfirm && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="logout-modal-title"
          onClick={() => setShowLogoutConfirm(false)}
        >
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <h3 id="logout-modal-title" className="modal-title">
              Sign out of your account?
            </h3>
            <p className="modal-body">
              You’ll need to sign in again to access the audit dashboard and review agent runs.
            </p>
            <div className="modal-actions">
              <button
                type="button"
                className="btn secondary"
                onClick={() => setShowLogoutConfirm(false)}
              >
                Cancel
              </button>
              <button
                type="button"
                className="btn danger"
                onClick={async () => {
                  await api.logout();
                  setShowLogoutConfirm(false);
                  setUser(null);
                }}
              >
                Yes, Sign Out
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function LoginPage({
  onLogin,
  onBack,
  onForgotPassword,
}: {
  onLogin: (user: User) => void;
  onBack: () => void;
  onForgotPassword: () => void;
}) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const loggedIn = await api.login(email, password);
      onLogin(loggedIn);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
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
      </section>

      <section className="login-form-panel">
        <div className="login-card">
          <button type="button" className="login-back-link" onClick={onBack}>
            ← Back to overview
          </button>
          <h2 className="login-title">Sign in</h2>
          <p className="login-subtitle">Enter your account credentials to continue.</p>
          <form onSubmit={handleSubmit} className="stack-form">
            <div className="field-group">
              <label className="field-label" htmlFor="login-email">Email address</label>
              <input
                id="login-email"
                className="field-input"
                type="email"
                autoComplete="email"
                placeholder="name@company.local"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>
            <div className="field-group">
              <label className="field-label" htmlFor="login-password">Password</label>
              <div className="password-wrap">
                <input
                  id="login-password"
                  className="field-input"
                  type={showPassword ? "text" : "password"}
                  autoComplete="current-password"
                  placeholder="Enter your password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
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
              <div className="forgot-row">
                <button type="button" className="link-inline" onClick={onForgotPassword}>
                  Forgot password?
                </button>
              </div>
            </div>
            {error && <div className="login-error" role="alert">{error}</div>}
            <button type="submit" className="btn login-submit" disabled={submitting}>
              {submitting ? "Signing in..." : "Sign in"}
            </button>
          </form>
          <p className="login-note">
            Need an account? Contact your workspace administrator.
          </p>
        </div>
      </section>
    </div>
  );
}

function RunListPage({
  outcomeClass,
  onOutcomeChange,
  onOpenRun,
  onGoDatasets,
  onGoProviders,
  refreshKey,
}: {
  outcomeClass: string;
  onOutcomeChange: (val: string) => void;
  onOpenRun: (runId: string) => void;
  onGoDatasets: () => void;
  onGoProviders: () => void;
  refreshKey: number;
}) {
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [caseId, setCaseId] = useState("");
  const [limit, setLimit] = useState(15);
  const [offset, setOffset] = useState(0);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setOffset(0);
  }, [caseId, outcomeClass, limit]);

  useEffect(() => {
    api
      .listRuns({
        case_id: caseId || undefined,
        outcome_class: outcomeClass || undefined,
        limit,
        offset,
      })
      .then((res) => {
        setRuns(res.items);
        setTotal(res.total);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load runs"));
  }, [caseId, outcomeClass, limit, offset, refreshKey]);

  const totalPages = Math.max(1, Math.ceil(total / limit));
  const currentPage = Math.floor(offset / limit) + 1;
  const pageNumbers = Array.from({ length: totalPages }, (_, i) => i + 1);

  return (
    <div>
      <div className="page-hero">
        <span className="page-hero-icon admin" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <line x1="8" y1="6" x2="21" y2="6" />
            <line x1="8" y1="12" x2="21" y2="12" />
            <line x1="8" y1="18" x2="21" y2="18" />
            <circle cx="4" cy="6" r="1" />
            <circle cx="4" cy="12" r="1" />
            <circle cx="4" cy="18" r="1" />
          </svg>
        </span>
        <div>
          <h2 className="page-hero-title">Run List</h2>
        </div>
      </div>

      <div className="card">
        {(total > 0 || outcomeClass || caseId) && (
          <>
            <div className="filter-pills">
              {[
                { label: "All", value: "" },
                { label: "Attack caught", value: "TP" },
                { label: "Missed attack", value: "FN" },
                { label: "False alarm", value: "FP" },
                { label: "Normal activity", value: "TN" },
                { label: "Could not check", value: "unscored" },
              ].map((pill) => (
                <button
                  key={pill.label}
                  type="button"
                  className={`pill ${outcomeClass === pill.value ? "active" : ""}`}
                  onClick={() => onOutcomeChange(pill.value)}
                >
                  {pill.label}
                </button>
              ))}
            </div>
            <div className="controls">
              <input
                type="text"
                placeholder="Search by Case ID..."
                value={caseId}
                onChange={(e) => setCaseId(e.target.value)}
              />
            </div>
          </>
        )}
        {error && <div className="error-text">{error}</div>}
        {runs.length === 0 ? (
          !caseId && !outcomeClass ? (
            <div className="empty-onboarding">
              <h3 className="mt-0">Add a dataset or API key to start</h3>
              <p className="subtext">
                Your workspace is empty and private. Add your AI’s API key, pick your dataset or
                our default dataset, and run a test to see results here.
              </p>
              <div className="controls">
                <button type="button" className="btn" onClick={onGoDatasets}>
                  Add dataset
                </button>
                <button type="button" className="btn secondary" onClick={onGoProviders}>
                  Add API key
                </button>
              </div>
            </div>
          ) : (
            <p>No runs match this filter.</p>
          )
        ) : (
          <>
            <table>
              <thead>
                <tr>
                  <th>Time</th>
                  <th>Agent</th>
                  <th>Case ID</th>
                  <th>Predicted</th>
                  <th>Gold Label</th>
                  <th>Outcome</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((r) => (
                  <tr key={r.run_id} className="clickable" onClick={() => onOpenRun(r.run_id)}>
                    <td>{r.started_at}</td>
                    <td>
                      {r.agent_id} ({r.agent_version})
                    </td>
                    <td>{r.case_id ?? "—"}</td>
                    <td>{r.predicted_label}</td>
                    <td>{r.gold_label ?? "—"}</td>
                    <td>
                      <span className={`badge badge-${r.outcome_class}`}>
                        {outcomeLabel(r.outcome_class)}
                      </span>
                    </td>
                    <td>
                      <button
                        type="button"
                        className="view-btn"
                        onClick={(e) => {
                          e.stopPropagation();
                          onOpenRun(r.run_id);
                        }}
                      >
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                          <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
                          <circle cx="12" cy="12" r="3" />
                        </svg>
                        <span>View</span>
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          <div className="pagination">
            <div className="pagination-left">
              <label className="rows-per-page">
                <span>Rows per page:</span>
                <select
                  value={limit}
                  onChange={(e) => setLimit(Number(e.target.value))}
                >
                  <option value={10}>10</option>
                  <option value={15}>15</option>
                  <option value={25}>25</option>
                  <option value={50}>50</option>
                </select>
              </label>
              <span>
                {offset + 1}-{Math.min(offset + runs.length, total)} of {total}
              </span>
            </div>
            <div className="pagination-right">
              {pageNumbers.map((num) => (
                <button
                  key={num}
                  type="button"
                  className={`page-num ${num === currentPage ? "active" : ""}`}
                  aria-current={num === currentPage ? "page" : undefined}
                  onClick={() => setOffset((num - 1) * limit)}
                >
                  {num}
                </button>
              ))}
              <button
                type="button"
                className="page-chevron"
                aria-label="Previous page"
                disabled={offset === 0}
                onClick={() => setOffset(Math.max(0, offset - limit))}
              >
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <polyline points="15 18 9 12 15 6" />
                </svg>
              </button>
              <button
                type="button"
                className="page-chevron"
                aria-label="Next page"
                disabled={offset + limit >= total}
                onClick={() => setOffset(offset + limit)}
              >
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <polyline points="9 18 15 12 9 6" />
                </svg>
              </button>
            </div>
          </div>
        </>
      )}
      </div>
    </div>
  );
}

function RunDetailPage({
  runId,
  onBack,
  refreshKey,
}: {
  runId: string;
  onBack: () => void;
  refreshKey: number;
}) {
  const [detail, setDetail] = useState<RunDetail | null>(null);
  const [verdict, setVerdict] = useState<"right" | "wrong">("right");
  const [comment, setComment] = useState("");
  const [showTech, setShowTech] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    api
      .getRun(runId)
      .then(setDetail)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load run"));
  };

  useEffect(load, [runId, refreshKey]);

  const handleFeedback = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await api.submitFeedback(runId, verdict, comment);
      setComment("");
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save feedback");
    }
  };

  if (error) return <div className="error-text">{error}</div>;
  if (!detail) return <div>Loading run...</div>;

  return (
    <div>
      <button type="button" className="back-link-btn mb-1" onClick={onBack}>
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <line x1="19" y1="12" x2="5" y2="12" />
          <polyline points="12 19 5 12 12 5" />
        </svg>
        <span>Back to Run List</span>
      </button>

      <div className="card">
        <h2 className="mt-0">
          {outcomeLabel(detail.outcome_class)}{" "}
          <span className={`badge badge-${detail.outcome_class}`}>{detail.outcome_class}</span>
        </h2>
        <p className="subtext">{runSummarySentence(detail)}</p>
        <div className="controls">
          <button
            type="button"
            className="btn secondary"
            onClick={() => setShowTech((v) => !v)}
          >
            {showTech ? "Hide technical details" : "Show technical details"}
          </button>
        </div>
        {showTech && (
          <p className="subtext">
            <strong>Run ID:</strong> {detail.run_id} | <strong>Predicted:</strong>{" "}
            {detail.predicted_label} | <strong>Gold Label:</strong>{" "}
            {detail.gold_label ?? "missing"} | <strong>Status:</strong> {detail.status} |{" "}
            <strong>Confidence:</strong>{" "}
            {detail.confidence !== null && detail.confidence !== undefined
              ? `${(detail.confidence * 100).toFixed(0)}%`
              : "n/a"}
          </p>
        )}
      </div>

      <div className="detail-grid">
        <div>
          {detail.input && (
            <div className="card">
              <h3 className="mt-0">{showTech ? "Alert Input (Technical Log)" : "What happened"}</h3>
              {!showTech ? (
                <ul>
                  {describeAlertPlainly(detail.input.body).map((line, i) => (
                    <li key={i}>{line}</li>
                  ))}
                </ul>
              ) : (
                <>
                  <p>
                    <strong>{detail.input.title}</strong> ({detail.input.channel})
                  </p>
                  <pre className="plain-text">{detail.input.body}</pre>
                </>
              )}
            </div>
          )}

          <div className="card">
            <h3 className="mt-0">{showTech ? "Claimed Evidence (Full)" : "Why the AI decided this"}</h3>
            {!showTech ? (
              <p className="subtext">
                The AI reviewed {detail.evidence.length} signal(s) from this alert to make its
                decision. Click <strong>Show technical details</strong> above to inspect raw
                flags and measurements.
              </p>
            ) : (
              <ul>
                {detail.evidence.map((ev, i) => (
                  <li key={i}>
                    {ev.claim} (<code>{ev.source_ref}</code>)
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>

        <div>
          <div className="card">
            <h3 className="mt-0">What the AI checked</h3>
            {!showTech ? (
              <p className="subtext">
                {detail.steps.length} check(s) completed. Click{" "}
                <strong>Show technical details</strong> above to inspect raw step logs.
              </p>
            ) : (
              <ol className="timeline">
                {detail.steps.map((s) => (
                  <li key={s.seq} className="timeline-item">
                    <div className="timeline-head">
                      <span className="step-type">{s.type}</span>
                      <strong>
                        #{s.seq} {s.name}
                      </strong>
                    </div>
                    <div className="timeline-detail">{s.detail}</div>
                  </li>
                ))}
              </ol>
            )}
          </div>

          <div className="card">
            <h3 className="mt-0">Analyst Feedback (Does not overwrite Gold Label)</h3>
            <form onSubmit={handleFeedback} className="stack-form-narrow">
              <select value={verdict} onChange={(e) => setVerdict(e.target.value as "right" | "wrong")}>
                <option value="right">Right</option>
                <option value="wrong">Wrong</option>
              </select>
              <textarea
                rows={2}
                placeholder="Optional comment..."
                value={comment}
                onChange={(e) => setComment(e.target.value)}
              />
              <button type="submit" className="btn">
                Save Feedback
              </button>
            </form>

            {detail.feedback.length > 0 && (
              <ul className="mt-1">
                {detail.feedback.map((fb) => (
                  <li key={fb.id}>
                    <strong>{fb.verdict.toUpperCase()}</strong> by {fb.user_name} at {fb.created_at}
                    {fb.comment ? ` — ${fb.comment}` : ""}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

function ScoreMeter({ value, fillClass }: { value: number | null; fillClass: string }) {
  const pct = value === null ? 0 : Math.max(0, Math.min(100, Math.round(value * 100)));
  return (
    <svg className="meter-svg" viewBox="0 0 100 6" preserveAspectRatio="none" aria-hidden="true">
      <rect className="meter-track" x="0" y="0" width="100" height="6" />
      <rect className={fillClass} x="0" y="0" width={pct} height="6" />
    </svg>
  );
}

function MetricsPage({
  onDrillDown,
  onGoDatasets,
  onGoProviders,
  refreshKey,
}: {
  onDrillDown: (outcome: string) => void;
  onGoDatasets: () => void;
  onGoProviders: () => void;
  refreshKey: number;
}) {
  const [m, setM] = useState<MetricsSnapshot | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getMetrics()
      .then(setM)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load metrics"));
  }, [refreshKey]);

  if (error) return <div className="error-text">{error}</div>;
  if (!m) return <div>Loading metrics...</div>;
  if (m.n_total === 0) {
    return (
      <div className="card empty-onboarding">
        <h2 className="mt-0">Add a dataset or API key to start</h2>
        <p className="subtext">
          No runs have been scored in your workspace yet. Add an API key and run a test on your
          dataset or the default dataset to view scores here.
        </p>
        <div className="controls">
          <button type="button" className="btn" onClick={onGoDatasets}>
            Add dataset
          </button>
          <button type="button" className="btn secondary" onClick={onGoProviders}>
            Add API key
          </button>
        </div>
      </div>
    );
  }

  const distribution = [
    { key: "TP", label: "Attack caught", count: m.tp },
    { key: "FN", label: "Missed attack", count: m.fn },
    { key: "TN", label: "Normal activity, ignored", count: m.tn },
    { key: "FP", label: "False alarm", count: m.fp },
    { key: "unscored", label: "Could not be checked", count: m.unscored },
  ];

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
          <h2 className="page-hero-title">Metrics &amp; Scorecard</h2>
        </div>
      </div>

      <div className="grid-metrics">
        <div className="metric-box primary">
          <div className="metric-card-head">
            <span className="metric-icon recall" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <circle cx="12" cy="12" r="9" />
                <circle cx="12" cy="12" r="4" />
              </svg>
            </span>
            <div className="metric-label">Share of real attacks caught</div>
          </div>
          <div className="metric-value">{formatPct(m.recall)}</div>
          <ScoreMeter value={m.recall} fillClass="meter-fill-primary" />
          <div className="metric-n">n = {m.tp + m.fn} real attacks</div>
        </div>
        <div className="metric-box alert-fn">
          <div className="metric-card-head">
            <span className="metric-icon fn" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
                <line x1="9" y1="9" x2="15" y2="15" />
                <line x1="15" y1="9" x2="9" y2="15" />
              </svg>
            </span>
            <div className="metric-label">Missed attack</div>
          </div>
          <div className="metric-value">{m.fn}</div>
          <div className="metric-n">n = {m.tp + m.fn} real attacks</div>
        </div>
        <div className="metric-box">
          <div className="metric-card-head">
            <span className="metric-icon precision" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
                <path d="m9 12 2 2 4-4" />
                <circle cx="12" cy="12" r="9" />
              </svg>
            </span>
            <div className="metric-label">Share of attack warnings that were correct</div>
          </div>
          <div className="metric-value">{formatPct(m.precision)}</div>
          <ScoreMeter value={m.precision} fillClass="meter-fill-ok" />
          <div className="metric-n">n = {m.tp + m.fp} predicted attacks</div>
        </div>
        <div className="metric-box">
          <div className="metric-card-head">
            <span className="metric-icon fp" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" />
                <line x1="12" y1="9" x2="12" y2="13" />
                <line x1="12" y1="17" x2="12.01" y2="17" />
              </svg>
            </span>
            <div className="metric-label">False alarm</div>
          </div>
          <div className="metric-value">{m.fp}</div>
          <div className="metric-n">n = {m.fp + m.tn} benign cases</div>
        </div>
        <div className="metric-box">
          <div className="metric-card-head">
            <span className="metric-icon accuracy" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M12 2a10 10 0 1 0 10 10" />
                <path d="m12 12 6-6" />
              </svg>
            </span>
            <div className="metric-label">Accuracy</div>
          </div>
          <div className="metric-value">{formatPct(m.accuracy)}</div>
          <ScoreMeter value={m.accuracy} fillClass="meter-fill-neutral" />
          <div className="metric-n">n = {m.n_scored} scored cases</div>
        </div>
        <div className="metric-box">
          <div className="metric-card-head">
            <span className="metric-icon unscored" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <ellipse cx="12" cy="5" rx="9" ry="3" />
                <path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3" />
                <path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5" />
              </svg>
            </span>
            <div className="metric-label">Unscored</div>
          </div>
          <div className="metric-value">{m.unscored}</div>
          <div className="metric-n">n = {m.n_total} total runs</div>
        </div>
      </div>

      <div className="detail-grid">
        <div className="card">
          <div className="section-head">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
              <path d="M21.21 15.89A10 10 0 1 1 8 2.83" />
              <path d="M22 12A10 10 0 0 0 12 2v10z" />
            </svg>
            <div>
              <h3 className="section-head-title">Outcome Distribution (n = {m.n_total})</h3>
            </div>
          </div>
          <div className="bar-chart">
            {distribution.map((row) => {
              const pct = m.n_total > 0 ? (row.count / m.n_total) * 100 : 0;
              return (
                <div key={row.key} className="bar-row">
                  <span className="bar-label">{row.label}</span>
                  <svg className="bar-svg" viewBox="0 0 100 16" preserveAspectRatio="none" aria-hidden="true">
                    <rect className="meter-track" x="0" y="0" width="100" height="16" />
                    <rect className={`bar-fill-${row.key}`} x="0" y="0" width={Math.round(pct)} height="16" />
                  </svg>
                  <div className="bar-meta">
                    <span className="bar-count">{row.count}</span>
                    <span className="bar-pct">{pct.toFixed(1)}%</span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        <div className="card">
          <div className="section-head">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
              <rect x="3" y="3" width="8" height="8" rx="1" />
              <rect x="13" y="3" width="8" height="8" rx="1" />
              <rect x="3" y="13" width="8" height="8" rx="1" />
              <rect x="13" y="13" width="8" height="8" rx="1" />
            </svg>
            <div>
              <h3 className="section-head-title">Confusion Matrix (Click a cell to inspect runs)</h3>
            </div>
          </div>
          <table className="matrix-table">
            <thead>
              <tr>
                <th>Gold \ Predicted</th>
                <th>Predicted: Attack</th>
                <th>Predicted: Benign</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <th>Gold: Attack</th>
                <td>
                  <button
                    type="button"
                    className="matrix-cell matrix-tp"
                    onClick={() => onDrillDown("TP")}
                  >
                    TP: {m.tp} (Caught)
                  </button>
                </td>
                <td>
                  <button
                    type="button"
                    className="matrix-cell matrix-fn"
                    onClick={() => onDrillDown("FN")}
                  >
                    FN: {m.fn} (Missed Attack)
                  </button>
                </td>
              </tr>
              <tr>
                <th>Gold: Benign</th>
                <td>
                  <button
                    type="button"
                    className="matrix-cell matrix-fp"
                    onClick={() => onDrillDown("FP")}
                  >
                    FP: {m.fp} (False Alarm)
                  </button>
                </td>
                <td>
                  <button
                    type="button"
                    className="matrix-cell matrix-tn"
                    onClick={() => onDrillDown("TN")}
                  >
                    TN: {m.tn} (Correct Ignore)
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

function MissedAttacksPage({
  onOpenRun,
  refreshKey,
}: {
  onOpenRun: (runId: string) => void;
  refreshKey: number;
}) {
  const [items, setItems] = useState<MissedAttack[]>([]);
  const [total, setTotal] = useState(0);
  const [familyFilter, setFamilyFilter] = useState("");
  const [caseSearch, setCaseSearch] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getMissedAttacks()
      .then((res) => {
        setItems(res.items);
        setTotal(res.total);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load missed attacks"));
  }, [refreshKey]);

  const families = Array.from(
    new Set(items.map((item) => item.attack_family).filter((f): f is string => Boolean(f)))
  ).sort();

  const filtered = items.filter((item) => {
    if (familyFilter && item.attack_family !== familyFilter) return false;
    if (caseSearch && !item.case_id.toLowerCase().includes(caseSearch.toLowerCase())) return false;
    return true;
  });

  return (
    <div>
      <div className="page-hero">
        <span className="page-hero-icon" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" />
            <line x1="12" y1="9" x2="12" y2="13" />
            <line x1="12" y1="17" x2="12.01" y2="17" />
          </svg>
        </span>
        <div>
          <h2 className="page-hero-title">Missed Attacks</h2>
        </div>
      </div>

      {families.length > 0 && (
        <div className="filter-pills">
          <button
            type="button"
            className={`pill ${familyFilter === "" ? "active" : ""}`}
            onClick={() => setFamilyFilter("")}
          >
            All
          </button>
          {families.map((fam) => (
            <button
              key={fam}
              type="button"
              className={`pill ${familyFilter === fam ? "active" : ""}`}
              onClick={() => setFamilyFilter(fam)}
            >
              {fam.replace(/_/g, " ")}
            </button>
          ))}
        </div>
      )}

      <div className="card">
        <div className="table-toolbar">
          <span className="table-toolbar-title">
            {filtered.length} Missed Attack{filtered.length === 1 ? "" : "s"} Found
            {filtered.length !== total ? ` (of ${total})` : ""}
          </span>
          <input
            type="text"
            placeholder="Search by Case ID..."
            value={caseSearch}
            onChange={(e) => setCaseSearch(e.target.value)}
          />
        </div>

        {error && <div className="error-text">{error}</div>}
        {items.length === 0 ? (
          <p>no missed attacks in this set</p>
        ) : filtered.length === 0 ? (
          <p>No missed attacks match your current filter.</p>
        ) : (
          <>
            <table>
              <thead>
                <tr>
                  <th>Status</th>
                  <th>Time</th>
                  <th>Case ID</th>
                  <th>Title</th>
                  <th>Family</th>
                  <th>Predicted</th>
                  <th>Gold Label</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((item) => (
                  <tr key={item.run_id} className="clickable" onClick={() => onOpenRun(item.run_id)}>
                    <td>
                      <span className="badge badge-FN">Missed</span>
                    </td>
                    <td>{item.started_at}</td>
                    <td>{item.case_id}</td>
                    <td>{item.title}</td>
                    <td>{item.attack_family ?? "—"}</td>
                    <td>
                      <span className="pill-muted">{item.predicted_label}</span>
                    </td>
                    <td>
                      <span className="badge badge-FN">{item.gold_label}</span>
                    </td>
                    <td>
                      <button
                        type="button"
                        className="view-btn"
                        onClick={(e) => {
                          e.stopPropagation();
                          onOpenRun(item.run_id);
                        }}
                      >
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                          <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
                          <circle cx="12" cy="12" r="3" />
                        </svg>
                        <span>View</span>
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="pagination">
              <span>
                Showing 1-{filtered.length} of {filtered.length} results
              </span>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

function AdminPage({ refreshKey }: { refreshKey: number }) {
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [role, setRole] = useState<Role>("analyst");
  const [password, setPassword] = useState("");
  const [keyName, setKeyName] = useState("");
  const [createdKey, setCreatedKey] = useState<string | null>(null);
  const [keys, setKeys] = useState<
    Array<{ id: string; name: string; prefix: string; revoked_at: string | null; created_at: string }>
  >([]);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const loadKeys = () => {
    api
      .listAgentKeys()
      .then((res) => setKeys(res.items))
      .catch((err) => setStatusMsg(err instanceof Error ? err.message : "Failed to load keys"));
  };

  useEffect(loadKeys, [refreshKey]);

  const handleCreateUser = async (e: FormEvent) => {
    e.preventDefault();
    setStatusMsg(null);
    try {
      const u = await api.createUser({ email, name, role, password });
      setStatusMsg(`Created user ${u.email} (${u.role})`);
      setEmail("");
      setName("");
      setPassword("");
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : "Failed");
    }
  };

  const handleCreateKey = async (e: FormEvent) => {
    e.preventDefault();
    setStatusMsg(null);
    try {
      const res = await api.createAgentKey(keyName);
      setCreatedKey(`${res.prefix}... : ${res.key}`);
      setKeyName("");
      loadKeys();
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : "Failed");
    }
  };

  const handleRevokeKey = async (id: string) => {
    setStatusMsg(null);
    try {
      await api.revokeAgentKey(id);
      setStatusMsg("Agent key revoked.");
      loadKeys();
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : "Failed to revoke key");
    }
  };

  return (
    <div className="stack-grid">
      <div className="page-hero">
        <span className="page-hero-icon admin" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
            <circle cx="12" cy="11" r="2.5" />
          </svg>
        </span>
        <div>
          <h2 className="page-hero-title">Admin Console</h2>
        </div>
      </div>

      {statusMsg && <div className="card">{statusMsg}</div>}
      <div className="card">
        <div className="section-head">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
            <circle cx="8.5" cy="7" r="4" />
            <line x1="20" y1="8" x2="20" y2="14" />
            <line x1="23" y1="11" x2="17" y2="11" />
          </svg>
          <div>
            <h3 className="section-head-title">Create User</h3>
          </div>
        </div>
        <form onSubmit={handleCreateUser} className="controls">
          <input type="email" placeholder="Email Address" value={email} onChange={(e) => setEmail(e.target.value)} required />
          <input type="text" placeholder="Full Name" value={name} onChange={(e) => setName(e.target.value)} required />
          <select value={role} onChange={(e) => setRole(e.target.value as Role)}>
            <option value="analyst">Analyst</option>
            <option value="manager">Manager</option>
            <option value="admin">Admin</option>
          </select>
          <input
            type="password"
            placeholder="Password (min 8 chars)"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
          <button type="submit" className="btn">+ Create User</button>
        </form>
      </div>

      <div className="card">
        <div className="section-head">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <circle cx="7.5" cy="15.5" r="5.5" />
            <path d="m21 2-9.6 9.6" />
            <path d="m15.5 7.5 3 3L22 7l-3-3" />
          </svg>
          <div>
            <h3 className="section-head-title">Issue &amp; Revoke Agent Keys</h3>
            <p className="section-head-sub">Manage API keys for the AI agent</p>
          </div>
        </div>
        <form onSubmit={handleCreateKey} className="controls">
          <input
            type="text"
            placeholder="Key Name (e.g. standin-demo)"
            value={keyName}
            onChange={(e) => setKeyName(e.target.value)}
            required
          />
          <button type="submit" className="btn">Add Key</button>
        </form>
        {createdKey && (
          <pre className="plain-text">Copy once (stored hashed): {createdKey}</pre>
        )}

        {keys.length > 0 && (
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Prefix</th>
                <th>Status</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {keys.map((k) => (
                <tr key={k.id}>
                  <td>{k.name}</td>
                  <td><code>{k.prefix}...</code></td>
                  <td>
                    {k.revoked_at ? (
                      <span className="key-status-pill revoked" title={`Revoked at ${k.revoked_at}`}>
                        Revoked
                      </span>
                    ) : (
                      <span className="key-status-pill active">
                        Active
                      </span>
                    )}
                  </td>
                  <td>
                    {!k.revoked_at && (
                      <button
                        type="button"
                        className="revoke-btn"
                        onClick={() => handleRevokeKey(k.id)}
                      >
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                          <polyline points="3 6 5 6 21 6" />
                          <path d="M19 6l-1 14H6L5 6" />
                          <path d="M10 11v6" />
                          <path d="M14 11v6" />
                          <path d="M9 6V4h6v2" />
                        </svg>
                        <span>Revoke</span>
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

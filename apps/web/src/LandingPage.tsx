import { useState } from "react";
import { BrandLogo } from "./BrandLogo";

interface LandingPageProps {
  onSignIn: () => void;
  onSignUp: () => void;
}

export function LandingPage({ onSignIn, onSignUp }: LandingPageProps) {
  const [openFaq, setOpenFaq] = useState<number | null>(null);

  const toggleFaq = (idx: number, e: React.MouseEvent) => {
    e.preventDefault();
    setOpenFaq((prev) => (prev === idx ? null : idx));
  };

  return (
    <div className="lp-root">
      <header className="lp-nav">
        <div className="lp-nav-inner">
          <div className="lp-brand">
            <BrandLogo variant="light" />
          </div>
          <nav className="lp-nav-links" aria-label="Landing navigation">
            <a href="#how-it-works">How It Works</a>
            <a href="#capabilities">Capabilities</a>
            <a href="#security">Security</a>
            <a href="#faq">FAQ</a>
          </nav>
          <div className="lp-nav-actions">
            <button type="button" className="btn lp-nav-cta" onClick={onSignIn}>
              Sign In
            </button>
          </div>
        </div>
      </header>

      <section className="lp-hero">
        <div className="lp-hero-inner">
          <div className="lp-hero-copy">
            <h1 className="lp-h1">
              Verify whether your <span className="lp-h1-accent">AI security agent</span> actually catches attacks.
            </h1>
            <p className="lp-lead">
              An independent web dashboard and audit trail that compares every agent verdict
              against labelled ground truth, exposes missed attacks, and preserves human review
              separately from official scores.
            </p>
            <div className="lp-hero-actions">
              <button type="button" className="btn lp-btn-lg" onClick={onSignUp}>
                Create Enterprise Account
              </button>
            </div>
          </div>

          <div className="lp-hero-visual">
            <img
              src="https://landrick-shreethemes.vercel.app/layouts/landing/assets/images/illustrator/working_with_computer.svg"
              alt="Security analyst reviewing AI agent audits"
              className="lp-hero-illustration"
            />
          </div>
        </div>
      </section>

      <section id="how-it-works" className="lp-section">
        <div className="lp-section-inner">
          <div className="lp-section-head">
            <h2 className="lp-h2">How It Works</h2>
            <p className="lp-section-sub">
              One consistent ingest pipeline for both test fixtures and real AI models.
            </p>
          </div>
          <div className="lp-steps-grid">
            <article className="lp-step-card">
              <div className="soft-icon-badge soft-tilt-a" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M12 20h9" />
                  <path d="M16.5 3.5a2.12 2.12 0 1 1 3 3L7 19l-4 1 1-4Z" />
                </svg>
              </div>
              <span className="lp-step-num">01</span>
              <h3>Ingest Agent Run</h3>
              <p>
                An agent posts its verdict, confidence, ordered steps, and cited evidence to
                <code> POST /api/v1/runs</code> using a revocable bearer key.
              </p>
            </article>
            <article className="lp-step-card">
              <div className="soft-icon-badge soft-tilt-b" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
                  <rect x="6" y="6" width="12" height="12" rx="1.5" />
                  <circle cx="6" cy="6" r="2" />
                  <circle cx="18" cy="6" r="2" />
                  <circle cx="6" cy="18" r="2" />
                  <circle cx="18" cy="18" r="2" />
                </svg>
              </div>
              <span className="lp-step-num">02</span>
              <h3>Score Against Ground Truth</h3>
              <p>
                The pure scorer compares <code>predicted_label</code> vs <code>gold_label</code> and
                persists exact <code>TP/FP/TN/FN/unscored</code> snapshot counts in Postgres.
              </p>
            </article>
            <article className="lp-step-card">
              <div className="soft-icon-badge soft-tilt-c" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h7" />
                  <path d="M14 2v6h6" />
                  <line x1="8" y1="13" x2="12" y2="13" />
                  <line x1="8" y1="17" x2="10" y2="17" />
                  <circle cx="17.5" cy="17.5" r="2.5" />
                  <path d="m19.5 19.5 2 2" />
                </svg>
              </div>
              <span className="lp-step-num">03</span>
              <h3>Audit &amp; Review</h3>
              <p>
                Analysts inspect missed attacks, verify plain-text alert telemetry, and save
                right/wrong feedback without overwriting dataset labels.
              </p>
            </article>
          </div>
        </div>
      </section>

      <section className="lp-section lp-showcase" aria-label="Enterprise evaluation workflow">
        <div className="lp-section-inner lp-split">
          <div className="lp-split-visual">
            <img
              src="https://landrick-shreethemes.vercel.app/layouts/landing/assets/images/illustrator/app.svg"
              alt="Clean enterprise evaluation workflow"
              className="lp-split-illustration"
            />
          </div>
          <div className="lp-split-copy">
            <h2 className="lp-h2">Compare every AI agent on the same cases.</h2>
            <p className="lp-split-lead">
              Keep your workspace calm and organized — upload datasets, plug in your API keys,
              and inspect where models agree or miss real attacks in one place.
            </p>
            <ul className="lp-check-list">
              <li>
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <polyline points="20 6 9 17 4 12" />
                </svg>
                <span>Every percentage paired with <code>n</code> so missed attacks stay visible</span>
              </li>
              <li>
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <polyline points="20 6 9 17 4 12" />
                </svg>
                <span>Zero-I/O classifier verified by 48 automated pytest checks</span>
              </li>
              <li>
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <polyline points="20 6 9 17 4 12" />
                </svg>
                <span>Analyst, manager, and admin roles checked server-side</span>
              </li>
              <li>
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <polyline points="20 6 9 17 4 12" />
                </svg>
                <span>CSV &amp; JSONL uploads with plain-text sanitization</span>
              </li>
              <li>
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <polyline points="20 6 9 17 4 12" />
                </svg>
                <span>Encrypted provider keys with HTTPS-only SSRF protection</span>
              </li>
              <li>
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <polyline points="20 6 9 17 4 12" />
                </svg>
                <span>Side-by-side Recall, FN, and disagreement breakdown</span>
              </li>
            </ul>
            <button type="button" className="btn lp-btn-lg" onClick={onSignUp}>
              Get Started
            </button>
          </div>
        </div>
      </section>

      <section id="capabilities" className="lp-section lp-section-alt">
        <div className="lp-section-inner">
          <div className="lp-section-head">
            <h2 className="lp-h2">Built for Honest Evaluation</h2>
            <p className="lp-section-sub">
              Focused on what SOC teams actually need to decide whether to trust an AI agent.
            </p>
          </div>
          <div className="lp-bento">
            <article className="lp-bento-card lp-bento-wide">
              <div className="soft-icon-badge soft-tilt-b" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
                  <rect x="3" y="3" width="7" height="7" rx="1.5" />
                  <rect x="14" y="3" width="7" height="7" rx="1.5" />
                  <rect x="3" y="14" width="7" height="7" rx="1.5" />
                  <rect x="14" y="14" width="7" height="7" rx="1.5" />
                </svg>
              </div>
              <h3>Recall-First Scorecard &amp; Confusion Matrix</h3>
              <p>
                Surface Recall and False Negatives first, pair every ratio with its denominator
                <code> n</code>, and click any cell in the 2×2 Confusion Matrix to jump directly to
                the matching runs.
              </p>
            </article>
            <article className="lp-bento-card">
              <div className="soft-icon-badge soft-tilt-a" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" />
                  <line x1="12" y1="9" x2="12" y2="13" />
                  <circle cx="12" cy="17" r="0.6" />
                </svg>
              </div>
              <h3>Dedicated Missed Attacks Queue</h3>
              <p>
                Every False Negative appears in its own triage view with dynamic attack-family
                filter pills and Case ID search.
              </p>
            </article>
            <article className="lp-bento-card">
              <div className="soft-icon-badge soft-tilt-c" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                  <path d="M14 2v6h6" />
                  <line x1="8" y1="13" x2="16" y2="13" />
                  <line x1="8" y1="17" x2="13" y2="17" />
                </svg>
              </div>
              <h3>Plain-Text Decision Traces</h3>
              <p>
                HTML tags are stripped on ingest and rendered as plain text with a 2-column
                timeline of every step and cited evidence.
              </p>
            </article>
            <article className="lp-bento-card lp-bento-wide">
              <div className="soft-icon-badge soft-tilt-a" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
                  <path d="m9 12 2 2 4-4" />
                </svg>
              </div>
              <h3>Human-in-the-Loop Feedback &amp; Audit Trail</h3>
              <p>
                Analysts mark runs Right or Wrong with comments that persist with user name and
                timestamp — keeping human judgment cleanly separated from imported dataset labels.
              </p>
            </article>
          </div>
        </div>
      </section>

      <section id="security" className="lp-section">
        <div className="lp-section-inner">
          <div className="lp-section-head">
            <h2 className="lp-h2">Security Controls Built In</h2>
            <p className="lp-section-sub">
              Designed as a security product from the first commit.
            </p>
          </div>
          <div className="lp-sec-grid">
            <div className="lp-sec-item">
              <div className="soft-icon-badge soft-icon-sm soft-tilt-a" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
                  <rect x="3" y="11" width="18" height="11" rx="2" />
                  <path d="M7 11V7a5 5 0 0 1 10 0v4" />
                </svg>
              </div>
              <strong>Strict CSP &amp; XSS Defense</strong>
              <span><code>default-src 'self'</code>, zero inline styles, HTML stripped on ingest.</span>
            </div>
            <div className="lp-sec-item">
              <div className="soft-icon-badge soft-icon-sm soft-tilt-b" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
                  <circle cx="12" cy="11" r="2.2" />
                </svg>
              </div>
              <strong>Hardened Sessions</strong>
              <span>Argon2id password hashing, signed HttpOnly cookies, and login lockout.</span>
            </div>
            <div className="lp-sec-item">
              <div className="soft-icon-badge soft-icon-sm soft-tilt-c" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
                  <circle cx="7.5" cy="15.5" r="4.5" />
                  <path d="m11 12 9-9" />
                  <path d="m16 7 3 3" />
                </svg>
              </div>
              <strong>Revocable Agent Keys</strong>
              <span>256-bit tokens hashed with SHA-256 at rest and revocable without redeploy.</span>
            </div>
            <div className="lp-sec-item">
              <div className="soft-icon-badge soft-icon-sm soft-tilt-a" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M4 17V7a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2z" />
                  <line x1="9" y1="9" x2="15" y2="9" />
                  <line x1="9" y1="13" x2="12" y2="13" />
                </svg>
              </div>
              <strong>Prompt-Injection Isolation</strong>
              <span>Untrusted alert text is never concatenated into LLM system prompts.</span>
            </div>
          </div>
        </div>
      </section>

      <section id="faq" className="lp-section lp-section-alt">
        <div className="lp-section-inner lp-faq-wrap">
          <div className="lp-section-head lp-faq-head">
            <h2 className="lp-h2">Frequently Asked Questions</h2>
            <p className="lp-section-sub">
              Quick answers about scoring, dataset integrity, and access control.
            </p>
          </div>
          <details className="lp-faq-item" name="faq-accordion" open={openFaq === 0}>
            <summary onClick={(e) => toggleFaq(0, e)}>Why isn’t Accuracy the headline metric?</summary>
            <p>
              In security datasets where most alerts are benign, a model that misses attacks can
              still report high accuracy. Showing Recall and Missed Attacks (FN) first prevents
              misleading scores.
            </p>
          </details>
          <details className="lp-faq-item" name="faq-accordion" open={openFaq === 1}>
            <summary onClick={(e) => toggleFaq(1, e)}>What happens when an agent times out or returns unknown?</summary>
            <p>
              Those runs are placed into the <strong>unscored</strong> bucket and counted openly.
              They are never dropped and never treated as True Negatives.
            </p>
          </details>
          <details className="lp-faq-item" name="faq-accordion" open={openFaq === 2}>
            <summary onClick={(e) => toggleFaq(2, e)}>Does analyst feedback overwrite the gold label?</summary>
            <p>
              No. Gold labels come from versioned datasets. Analyst right/wrong feedback is saved
              separately as an append-only audit trail.
            </p>
          </details>
          <details className="lp-faq-item" name="faq-accordion" open={openFaq === 3}>
            <summary onClick={(e) => toggleFaq(3, e)}>Can an analyst create users or revoke agent keys?</summary>
            <p>
              No. Access is enforced inside the FastAPI backend — only the <strong>admin</strong>{" "}
              role can manage users or issue/revoke agent keys.
            </p>
          </details>
        </div>
      </section>

      <footer className="lp-footer">
        <div className="lp-footer-inner">
          <div>
            <h2 className="lp-footer-title">Ready to inspect agent accuracy?</h2>
            <p className="lp-footer-sub">
              Sign in with your assigned analyst, manager, or admin account.
            </p>
          </div>
          <button type="button" className="btn lp-btn-lg" onClick={onSignIn}>
            Sign In
          </button>
        </div>
        <div className="lp-footer-meta">
          <span>AI Agent Audit &amp; Accuracy Dashboard</span>
          <a href="mailto:support@grizontech.com" className="lp-footer-email">
            support@grizontech.com
          </a>
        </div>
      </footer>
    </div>
  );
}

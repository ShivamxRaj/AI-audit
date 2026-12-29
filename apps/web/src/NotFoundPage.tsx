import { BrandLogo } from "./BrandLogo";

export function NotFoundPage({ onGoHome }: { onGoHome: () => void }) {
  return (
    <div className="nf-root">
      <div className="nf-card">
        <div className="nf-brand">
          <BrandLogo variant="light" />
        </div>
        <div className="nf-code" aria-hidden="true">404</div>
        <h1 className="nf-title">Page not found</h1>
        <p className="nf-text">
          The page you’re looking for doesn’t exist or may have been moved.
        </p>
        <button type="button" className="btn lp-btn-lg" onClick={onGoHome}>
          Back to Home
        </button>
      </div>
    </div>
  );
}

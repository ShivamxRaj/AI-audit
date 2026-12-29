interface BrandLogoProps {
  variant?: "light" | "dark" | "blue-panel";
  iconOnly?: boolean;
}

export function BrandLogo({ variant = "light", iconOnly = false }: BrandLogoProps) {
  return (
    <span className={`brand-mark brand-mark-${variant}`}>
      <svg
        className="brand-bars-svg"
        viewBox="0 0 36 32"
        fill="none"
        stroke="currentColor"
        strokeWidth="2.6"
        strokeLinecap="round"
        aria-hidden="true"
      >
        <line x1="6" y1="12" x2="6" y2="20" />
        <line x1="12" y1="8" x2="12" y2="24" />
        <line x1="18" y1="4" x2="18" y2="28" />
        <line x1="24" y1="8" x2="24" y2="24" />
        <line x1="30" y1="12" x2="30" y2="20" />
      </svg>
      {!iconOnly && (
        <span className="brand-wordmark">
          <strong className="brand-word-strong">ai agent</strong>
          <span className="brand-word-light">audit</span>
        </span>
      )}
    </span>
  );
}

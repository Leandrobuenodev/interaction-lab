import type { ReactNode } from 'react';

type DisclosureSummaryProps = { children: ReactNode };

export function DisclosureSummary({ children }: DisclosureSummaryProps) {
  return (
    <summary>
      <svg className="disclosure-chevron" width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <path d="m9 6 6 6-6 6" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      {children}
    </summary>
  );
}

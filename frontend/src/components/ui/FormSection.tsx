import type { ReactNode } from "react";

interface FormSectionProps {
  title: string;
  description?: string;
  stepNumber?: number;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
}

export function FormSection({
  title,
  description,
  stepNumber,
  action,
  children,
  className = "",
}: FormSectionProps) {
  return (
    <section className={`ds-card p-6 space-y-4 ${className}`}>
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-3 border-b border-[var(--border-subtle)]">
        <div className="flex items-center gap-3">
          {stepNumber !== undefined && (
            <span className="h-7 w-7 rounded-full bg-[var(--accent-soft)] text-[var(--accent-primary)] text-xs font-bold flex items-center justify-center shrink-0">
              {stepNumber}
            </span>
          )}
          <div>
            <h2 className="text-base font-semibold text-[var(--text-primary)]">{title}</h2>
            {description && (
              <p className="text-xs text-[var(--text-secondary)] mt-0.5">{description}</p>
            )}
          </div>
        </div>
        {action && <div className="shrink-0">{action}</div>}
      </div>
      {children}
    </section>
  );
}

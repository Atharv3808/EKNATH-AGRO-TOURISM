import type { ReactNode } from "react";

interface DashboardCardProps {
  label: string;
  value: string | number;
  subtitle?: string;
  icon?: ReactNode;
  accent?: "default" | "primary" | "success";
  badge?: string;
}

export function DashboardCard({
  label,
  value,
  subtitle,
  icon,
  accent = "default",
  badge,
}: DashboardCardProps) {
  const valueColor =
    accent === "primary"
      ? "text-[var(--accent-primary)]"
      : accent === "success"
      ? "text-[var(--accent-success)]"
      : "text-[var(--text-primary)]";

  return (
    <div className="ds-card p-5 sm:p-6 flex flex-col justify-between gap-3 transition-colors hover:border-[var(--accent-primary)]/30">
      <div className="flex items-start justify-between gap-3">
        <span className="text-xs font-medium uppercase tracking-wider text-[var(--text-secondary)]">
          {label}
        </span>
        {icon && (
          <div className="h-10 w-10 rounded-xl bg-[var(--accent-soft)] text-[var(--accent-primary)] flex items-center justify-center shrink-0">
            {icon}
          </div>
        )}
      </div>

      <div>
        <div className={`text-3xl font-semibold tracking-tight tabular-nums ${valueColor}`}>{value}</div>
        {(subtitle || badge) && (
          <div className="mt-1.5 flex items-center gap-2 flex-wrap">
            {badge && (
              <span className="inline-flex items-center rounded-[var(--radius-pill)] bg-[var(--accent-success)]/15 text-[var(--accent-success)] px-2 py-0.5 text-[11px] font-semibold">
                {badge}
              </span>
            )}
            {subtitle && (
              <span className="text-xs text-[var(--text-secondary)]">{subtitle}</span>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

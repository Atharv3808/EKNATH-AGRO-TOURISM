export type StatusValue = string;

const STATUS_STYLES: Record<string, string> = {
  // Success / Paid / Confirmed
  PAID: "bg-[#10B981]/15 text-[#065F46] border-[#10B981]/30",
  CONFIRMED: "bg-[#10B981]/15 text-[#065F46] border-[#10B981]/30",
  CHECKED_IN: "bg-[#10B981]/15 text-[#065F46] border-[#10B981]/30",
  CHECKED_OUT: "bg-[#F3F4F6] text-[#111827] border-[#ECEEF2]",
  ACTIVE: "bg-[#10B981]/15 text-[#065F46] border-[#10B981]/30",
  HEALTHY: "bg-[#10B981]/15 text-[#065F46] border-[#10B981]/30",
  OK: "bg-[#10B981]/15 text-[#065F46] border-[#10B981]/30",

  // Pending / Partial / Issued / Tentative
  PENDING: "bg-[var(--accent-soft)] text-[var(--accent-primary)] border-[var(--accent-primary)]/25",
  PARTIALLY_PAID: "bg-[var(--accent-soft)] text-[var(--accent-primary)] border-[var(--accent-primary)]/25",
  ISSUED: "bg-[var(--accent-soft)] text-[var(--accent-primary)] border-[var(--accent-primary)]/25",
  TENTATIVE: "bg-[var(--accent-soft)] text-[var(--accent-primary)] border-[var(--accent-primary)]/25",
  DRAFT: "bg-[var(--bg-canvas)] text-[var(--text-secondary)] border-[var(--border-subtle)]",
  ENQUIRY: "bg-[var(--bg-canvas)] text-[var(--text-secondary)] border-[var(--border-subtle)]",
  INACTIVE: "bg-[var(--bg-canvas)] text-[var(--text-secondary)] border-[var(--border-subtle)]",

  // Failed / Cancelled / Error
  CANCELLED: "bg-red-50 text-red-700 border-red-200",
  FAILED: "bg-red-50 text-red-700 border-red-200",
  NO_SHOW: "bg-red-50 text-red-700 border-red-200",
  DEGRADED: "bg-red-50 text-red-700 border-red-200",
};

export function StatusBadge({ status }: { status: StatusValue }) {
  const normalized = (status || "").toUpperCase();
  const classes =
    STATUS_STYLES[normalized] ||
    "bg-[var(--bg-canvas)] text-[var(--text-secondary)] border-[var(--border-subtle)]";

  return (
    <span
      className={`inline-flex items-center rounded-[var(--radius-pill)] border px-2.5 py-0.5 text-xs font-semibold tracking-tight whitespace-nowrap ${classes}`}
    >
      {status.replace(/_/g, " ")}
    </span>
  );
}

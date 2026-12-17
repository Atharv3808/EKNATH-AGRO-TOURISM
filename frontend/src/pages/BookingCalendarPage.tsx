import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { apiFetch, type Booking } from "../lib/api";
import { StatusBadge } from "../components/StatusBadge";
import { EmptyState, LoadingSkeleton, PageHeader } from "../components/ui";

interface CalendarResponse {
  view: string;
  start_date: string;
  end_date: string;
  bookings: Booking[];
  resource_blocks: {
    id: number;
    resource_name: string;
    start_datetime: string;
    end_datetime: string;
    reason: string;
  }[];
}

export function BookingCalendarPage() {
  const [view, setView] = useState<"daily" | "weekly" | "monthly">("monthly");
  const [anchorDate, setAnchorDate] = useState(() => new Date().toISOString().slice(0, 10));

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["booking-calendar", view, anchorDate],
    queryFn: () =>
      apiFetch<CalendarResponse>(`/bookings/calendar/?view=${view}&date=${anchorDate}`),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Booking Calendar"
        subtitle="View scheduled stays, events, and maintenance blocks across daily, weekly, or monthly windows."
        actions={
          <>
            <div className="inline-flex rounded-[var(--radius-pill)] border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-1">
              {(["daily", "weekly", "monthly"] as const).map((m) => (
                <button
                  key={m}
                  type="button"
                  onClick={() => setView(m)}
                  className={`px-3.5 py-1 text-xs font-medium rounded-[var(--radius-pill)] capitalize transition ${
                    view === m
                      ? "bg-[var(--accent-primary)] text-white"
                      : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  {m}
                </button>
              ))}
            </div>
            <input
              type="date"
              value={anchorDate}
              onChange={(e) => setAnchorDate(e.target.value)}
              className="h-10 rounded-[var(--radius-pill)] border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-4 text-sm text-[var(--text-primary)] focus:border-[var(--accent-primary)] focus:outline-none"
            />
          </>
        }
      />

      {isLoading && <LoadingSkeleton rows={4} />}

      {isError && (
        <div className="ds-card border-red-200 bg-red-50/70 p-4 text-sm text-red-700">
          {(error as Error).message}
        </div>
      )}

      {data && (
        <div className="space-y-6">
          <div className="text-xs font-medium text-[var(--text-secondary)]">
            Window: {data.start_date} to {data.end_date} ({data.bookings.length} booking(s),{" "}
            {data.resource_blocks.length} maintenance block(s))
          </div>

          <section className="ds-card p-6 space-y-4">
            <h2 className="text-base font-semibold text-[var(--text-primary)]">
              Scheduled Bookings
            </h2>
            {data.bookings.length === 0 ? (
              <EmptyState
                title="No bookings in this window"
                description="Switch to another date or view mode to inspect scheduled bookings."
              />
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {data.bookings.map((b) => (
                  <Link
                    key={b.id}
                    to={`/bookings/${b.id}`}
                    className="rounded-2xl border border-[var(--border-subtle)] p-4 hover:border-[var(--accent-primary)] transition block bg-[var(--bg-canvas)]/30"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-[var(--accent-primary)] text-sm">
                        {b.booking_reference}
                      </span>
                      <StatusBadge status={b.status} />
                    </div>
                    <p className="text-sm font-medium text-[var(--text-primary)] mt-1.5">
                      {b.customer_name} ({b.guest_count} guests)
                    </p>
                    <p className="text-xs text-[var(--text-secondary)] mt-1">
                      {new Date(b.start_datetime).toLocaleString()} &rarr;{" "}
                      {new Date(b.end_datetime).toLocaleString()}
                    </p>
                    <p className="text-xs text-[var(--text-secondary)] mt-1">
                      Resources:{" "}
                      {b.items
                        .map((it) => it.resource_name)
                        .filter(Boolean)
                        .join(", ") || "Service-only"}
                    </p>
                  </Link>
                ))}
              </div>
            )}
          </section>

          {data.resource_blocks.length > 0 && (
            <section className="ds-card border-[var(--accent-primary)]/30 p-6 space-y-3">
              <h2 className="text-base font-semibold text-[var(--accent-primary)]">
                Maintenance / Hold Blocks
              </h2>
              {data.resource_blocks.map((blk) => (
                <div key={blk.id} className="text-sm text-[var(--text-primary)]">
                  <strong>{blk.resource_name}:</strong> {blk.reason} (
                  {new Date(blk.start_datetime).toLocaleDateString()} –{" "}
                  {new Date(blk.end_datetime).toLocaleDateString()})
                </div>
              ))}
            </section>
          )}
        </div>
      )}
    </div>
  );
}

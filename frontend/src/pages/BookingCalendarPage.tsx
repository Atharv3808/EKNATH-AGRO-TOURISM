import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { Plus } from "lucide-react";
import { apiFetch, type Booking } from "../lib/api";
import { StatusBadge } from "../components/StatusBadge";
import { EmptyState, LoadingSkeleton, PageHeader, PrimaryButton } from "../components/ui";
import { fetchAllPages } from "../lib/pagination";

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

interface ResourceRow {
  id: number;
  name: string;
  is_active: boolean;
}

export function BookingCalendarPage() {
  const { t } = useTranslation();
  const [view, setView] = useState<"daily" | "weekly" | "monthly">("monthly");
  const [anchorDate, setAnchorDate] = useState(() => new Date().toISOString().slice(0, 10));

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["booking-calendar", view, anchorDate],
    queryFn: () =>
      apiFetch<CalendarResponse>(`/bookings/calendar/?view=${view}&date=${anchorDate}`),
  });

  const { data: resources } = useQuery({
    queryKey: ["calendar-resources"],
    queryFn: () => fetchAllPages<ResourceRow>("/resources/?is_active=true"),
  });

  const totalResources = Math.max(1, (resources || []).length);

  const monthDays = useMemo(() => {
    if (!data || view !== "monthly") return [];
    const start = new Date(`${data.start_date}T00:00:00`);
    const end = new Date(`${data.end_date}T00:00:00`);
    const days: { iso: string; dayNum: number; bookedCount: number; status: "FREE" | "PARTIAL" | "FULL" }[] = [];
    for (let d = new Date(start); d <= end; d.setDate(d.getDate() + 1)) {
      const iso = d.toISOString().slice(0, 10);
      const dayStart = new Date(`${iso}T00:00:00`).getTime();
      const dayEnd = new Date(`${iso}T23:59:59`).getTime();
      const usedResources = new Set<number>();
      let genericCount = 0;
      for (const b of data.bookings) {
        if (b.status === "CANCELLED") continue;
        const bs = new Date(b.start_datetime).getTime();
        const be = new Date(b.end_datetime).getTime();
        if (bs <= dayEnd && be >= dayStart) {
          const itemRes = b.items.map((it) => it.resource).filter(Boolean) as number[];
          if (itemRes.length > 0) itemRes.forEach((id) => usedResources.add(id));
          else genericCount += 1;
        }
      }
      const bookedCount = usedResources.size + genericCount;
      const status = bookedCount === 0 ? "FREE" : bookedCount >= totalResources ? "FULL" : "PARTIAL";
      days.push({ iso, dayNum: d.getDate(), bookedCount, status });
    }
    return days;
  }, [data, view, totalResources]);

  const leadingBlanks = useMemo(() => {
    if (!data || view !== "monthly") return 0;
    return new Date(`${data.start_date}T00:00:00`).getDay();
  }, [data, view]);

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("calendar.title")}
        subtitle={t("calendar.subtitle")}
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
            <Link to="/bookings/new">
              <PrimaryButton>
                <Plus className="h-4 w-4" /> {t("calendar.newBooking")}
              </PrimaryButton>
            </Link>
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
          {view === "monthly" && monthDays.length > 0 && (
            <section className="ds-card p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-semibold">
                <span>
                  {data.start_date} – {data.end_date}
                </span>
                <div className="flex flex-wrap items-center gap-3">
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-3 w-3 rounded bg-emerald-200 border border-emerald-400" /> {t("calendar.available")}
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-3 w-3 rounded bg-amber-200 border border-amber-400" /> {t("calendar.partial")}
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-3 w-3 rounded bg-red-500" /> {t("calendar.full")}
                  </span>
                </div>
              </div>
              <div className="grid grid-cols-7 gap-2 text-center text-xs font-semibold text-[var(--text-secondary)]">
                {["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((d) => (
                  <div key={d} className="py-1">{d}</div>
                ))}
              </div>
              <div className="grid grid-cols-7 gap-2">
                {Array.from({ length: leadingBlanks }).map((_, i) => (
                  <div key={`blank-${i}`} />
                ))}
                {monthDays.map((day) => {
                  const colorCls =
                    day.status === "FULL"
                      ? "bg-red-600 text-white border-red-700"
                      : day.status === "PARTIAL"
                      ? "bg-amber-200 text-amber-950 border-amber-400"
                      : "bg-emerald-50 text-emerald-900 border-emerald-200";
                  return (
                    <button
                      key={day.iso}
                      type="button"
                      onClick={() => {
                        setAnchorDate(day.iso);
                        setView("daily");
                      }}
                      className={`rounded-xl border p-2.5 text-center transition hover:brightness-95 ${colorCls}`}
                    >
                      <span className="block text-sm font-bold">{day.dayNum}</span>
                      {day.bookedCount > 0 && (
                        <span className="block text-[10px] opacity-90">{day.bookedCount}/{totalResources}</span>
                      )}
                    </button>
                  );
                })}
              </div>
            </section>
          )}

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

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Calendar, ChevronLeft, ChevronRight } from "lucide-react";
import { apiFetch } from "../lib/api";
import { todayIST } from "../lib/date";
import { LoadingSkeleton, SecondaryButton } from "./ui";

export interface CalendarDayMetric {
  date: string;
  invoice_count: number;
  total_sales: string;
  taxable_amount: string;
  cgst_amount: string;
  sgst_amount: string;
  igst_amount: string;
  total_gst: string;
  total_discounts: string;
  amount_received: string;
  pending_amount: string;
  cancelled_invoices: number;
  booking_count: number;
  payment_status: "PAID" | "PARTIAL" | "UNPAID" | "NONE";
}

interface CalendarReportResponse {
  view: "monthly" | "weekly" | "daily";
  anchor_date: string;
  start_date: string;
  end_date: string;
  days: CalendarDayMetric[];
  selected_day_summary: CalendarDayMetric;
}

interface CalendarReportProps {
  serviceCategory?: string;
  itemCode?: string;
  paymentStatus?: string;
  invoiceStatus?: string;
  onSelectDateRange?: (dateFrom: string, dateTo: string) => void;
}

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

function shiftDate(iso: string, view: "monthly" | "weekly" | "daily", delta: number): string {
  const [y, m, d] = iso.split("-").map(Number);
  const dt = new Date(y, m - 1, d);
  if (view === "monthly") {
    dt.setMonth(dt.getMonth() + delta);
  } else if (view === "weekly") {
    dt.setDate(dt.getDate() + delta * 7);
  } else {
    dt.setDate(dt.getDate() + delta);
  }
  return `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}-${String(
    dt.getDate()
  ).padStart(2, "0")}`;
}

const STATUS_DOT: Record<CalendarDayMetric["payment_status"], string> = {
  PAID: "bg-emerald-500",
  PARTIAL: "bg-amber-500",
  UNPAID: "bg-red-500",
  NONE: "bg-slate-300",
};

export function CalendarReport({
  serviceCategory = "",
  itemCode = "",
  paymentStatus = "",
  invoiceStatus = "",
  onSelectDateRange,
}: CalendarReportProps) {
  const [view, setView] = useState<"monthly" | "weekly" | "daily">("monthly");
  const [anchorDate, setAnchorDate] = useState(todayIST);

  const params = new URLSearchParams({ view, date: anchorDate });
  if (serviceCategory) params.set("service_category", serviceCategory);
  if (itemCode.trim()) params.set("item_code", itemCode.trim());
  if (paymentStatus) params.set("payment_status", paymentStatus);
  if (invoiceStatus) params.set("invoice_status", invoiceStatus);

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["report-calendar", view, anchorDate, serviceCategory, itemCode, paymentStatus, invoiceStatus],
    queryFn: () => apiFetch<CalendarReportResponse>(`/reports/calendar/?${params.toString()}`),
  });

  const handleSelectDay = (dateIso: string) => {
    setAnchorDate(dateIso);
    onSelectDateRange?.(dateIso, dateIso);
  };

  const selected = data?.selected_day_summary;
  const firstDayOffset = (() => {
    if (!data?.days?.length || view !== "monthly") return 0;
    const [y, m, d] = data.days[0].date.split("-").map(Number);
    const jsDay = new Date(y, m - 1, d).getDay(); // 0=Sun..6=Sat
    return jsDay === 0 ? 6 : jsDay - 1; // Mon=0..Sun=6
  })();

  const [y, m] = anchorDate.split("-").map(Number);
  const monthLabel = new Date(y, m - 1, 1).toLocaleString("en-IN", {
    month: "long",
    year: "numeric",
  });

  return (
    <div className="space-y-6">
      <div className="ds-card p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Calendar className="h-5 w-5 text-[var(--accent-primary)]" />
            <h2 className="text-base font-semibold text-[var(--text-primary)]">{monthLabel}</h2>
            <div className="flex items-center gap-1 ml-2">
              <SecondaryButton
                size="sm"
                onClick={() => setAnchorDate(shiftDate(anchorDate, view, -1))}
              >
                <ChevronLeft className="h-3.5 w-3.5" />
              </SecondaryButton>
              <SecondaryButton
                size="sm"
                onClick={() => setAnchorDate(todayIST())}
              >
                Today
              </SecondaryButton>
              <SecondaryButton
                size="sm"
                onClick={() => setAnchorDate(shiftDate(anchorDate, view, 1))}
              >
                <ChevronRight className="h-3.5 w-3.5" />
              </SecondaryButton>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex rounded-[var(--radius-pill)] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-1">
              {(["monthly", "weekly", "daily"] as const).map((v) => (
                <button
                  key={v}
                  type="button"
                  onClick={() => setView(v)}
                  className={`px-3 py-1 text-xs font-medium rounded-[var(--radius-pill)] capitalize transition ${
                    view === v
                      ? "bg-[var(--accent-primary)] text-white"
                      : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  {v}
                </button>
              ))}
            </div>
            <input
              type="date"
              value={anchorDate}
              onChange={(e) => e.target.value && handleSelectDay(e.target.value)}
              className="ds-input py-1.5 px-3 text-xs"
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-4 text-[11px] text-[var(--text-secondary)]">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-emerald-500" /> Paid
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-amber-500" /> Partial
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-red-500" /> Unpaid
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-slate-300" /> No Invoices
          </span>
        </div>

        {isError && (
          <div role="alert" className="rounded-xl border border-red-200 bg-red-50/70 p-4 text-sm text-red-700">
            {(error as Error).message}
          </div>
        )}

        {isLoading ? (
          <LoadingSkeleton rows={4} />
        ) : (
          <div className="space-y-2">
            {view !== "daily" && (
              <div className="grid grid-cols-7 gap-2 text-center text-[11px] font-semibold uppercase text-[var(--text-secondary)]">
                {WEEKDAYS.map((w) => (
                  <div key={w} className="py-1">
                    {w}
                  </div>
                ))}
              </div>
            )}

            <div
              className={`grid gap-2 ${
                view === "daily" ? "grid-cols-1" : "grid-cols-2 sm:grid-cols-4 md:grid-cols-7"
              }`}
            >
              {view === "monthly" &&
                Array.from({ length: firstDayOffset }).map((_, i) => (
                  <div key={`pad-${i}`} className="hidden md:block rounded-xl bg-[var(--bg-canvas)]/30 min-h-[84px]" />
                ))}

              {(data?.days || []).map((day) => {
                const isSelected = day.date === anchorDate;
                const hasActivity = day.invoice_count > 0 || day.booking_count > 0;
                const dayNum = day.date.slice(8, 10);
                return (
                  <button
                    key={day.date}
                    type="button"
                    onClick={() => handleSelectDay(day.date)}
                    className={`text-left rounded-xl border p-2.5 min-h-[84px] transition flex flex-col justify-between ${
                      isSelected
                        ? "border-[var(--accent-primary)] bg-[var(--accent-soft)]/45 ring-2 ring-[var(--accent-primary)]/20"
                        : hasActivity
                        ? "border-[var(--border-subtle)] bg-[var(--bg-surface)] hover:border-[var(--accent-primary)]/60"
                        : "border-[var(--border-subtle)]/60 bg-[var(--bg-canvas)]/40 hover:bg-[var(--bg-surface)]"
                    }`}
                  >
                    <div className="flex items-center justify-between w-full">
                      <span
                        className={`text-xs font-semibold ${
                          isSelected ? "text-[var(--accent-primary)]" : "text-[var(--text-primary)]"
                        }`}
                      >
                        {view === "daily" ? day.date : Number(dayNum)}
                      </span>
                      <span
                        className={`h-2 w-2 rounded-full ${STATUS_DOT[day.payment_status]}`}
                        title={`Payment: ${day.payment_status}`}
                      />
                    </div>

                    <div className="space-y-0.5 mt-1">
                      {Number(day.total_sales) > 0 && (
                        <p className="text-[11px] font-bold text-[var(--text-primary)] truncate">
                          ₹{day.total_sales}
                        </p>
                      )}
                      <div className="flex items-center justify-between text-[10px] text-[var(--text-secondary)]">
                        {day.booking_count > 0 ? (
                          <span className="rounded bg-[var(--accent-soft)] px-1.5 py-0.5 text-[var(--accent-primary)] font-medium">
                            {day.booking_count} bk
                          </span>
                        ) : (
                          <span />
                        )}
                        {day.invoice_count > 0 && <span>{day.invoice_count} inv</span>}
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>
        )}
      </div>

      {selected && (
        <section className="ds-card p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-base font-semibold text-[var(--text-primary)]">
                Selected Date Summary: {selected.date}
              </h3>
              <p className="text-xs text-[var(--text-secondary)]">
                Complete daily sales, GST breakup, collections, and booking counts.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-3 text-sm">
            {[
              ["Total Invoices", String(selected.invoice_count)],
              ["Total Sales", `₹${selected.total_sales}`],
              ["Taxable Amount", `₹${selected.taxable_amount}`],
              ["Total CGST", `₹${selected.cgst_amount}`],
              ["Total SGST", `₹${selected.sgst_amount}`],
              ["Total IGST", `₹${selected.igst_amount}`],
              ["Total GST Collected", `₹${selected.total_gst}`],
              ["Total Discounts", `₹${selected.total_discounts}`],
              ["Amount Received", `₹${selected.amount_received}`],
              ["Pending Payment", `₹${selected.pending_amount}`],
              ["Cancelled Invoices", String(selected.cancelled_invoices)],
              ["Number of Bookings", String(selected.booking_count)],
            ].map(([label, val]) => (
              <div
                key={label}
                className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-canvas)]/40 p-3.5"
              >
                <p className="text-[11px] font-medium uppercase text-[var(--text-secondary)]">
                  {label}
                </p>
                <p className="text-base font-bold text-[var(--text-primary)] mt-1">{val}</p>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}

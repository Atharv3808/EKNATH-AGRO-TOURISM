import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertCircle,
  CalendarCheck,
  Clock,
  FilePlus2,
  FileText,
  IndianRupee,
  Plus,
  ReceiptIndianRupee,
  ShieldCheck,
} from "lucide-react";
import {
  apiFetch,
  downloadAuthenticatedFile,
  type Booking,
  type DashboardSummary,
  type PaginatedResponse,
} from "../lib/api";
import {
  DashboardCard,
  EmptyState,
  LoadingSkeleton,
  PageHeader,
  PrimaryButton,
  SecondaryButton,
} from "../components/ui";
import { StatusBadge } from "../components/StatusBadge";

const CHART_COLORS = ["#17634F", "#789E53", "#DDEBDD", "#6B7280", "#111827"];

const TOOLTIP_STYLE = {
  backgroundColor: "#FFFFFF",
  borderColor: "#ECEEF2",
  borderRadius: "14px",
  fontSize: "12px",
  color: "#111827",
  boxShadow: "0 4px 16px rgba(17, 24, 39, 0.06)",
};

interface GSTReportSummary {
  summary: {
    taxable_sales?: string;
    cgst_total?: string;
    sgst_total?: string;
    igst_total?: string;
    total_gst?: string;
  };
}

export function DashboardPage() {
  const { t } = useTranslation();
  const [range, setRange] = useState("month");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");

  const params = new URLSearchParams({ range });
  if (range === "custom" && dateFrom && dateTo) {
    params.set("date_from", dateFrom);
    params.set("date_to", dateTo);
  }

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["dashboard-summary", range, dateFrom, dateTo],
    queryFn: () => apiFetch<DashboardSummary>(`/dashboard/summary/?${params.toString()}`),
  });

  const { data: gstReport } = useQuery({
    queryKey: ["dashboard-gst", range, dateFrom, dateTo],
    queryFn: () => apiFetch<GSTReportSummary>(`/reports/gst/?${params.toString()}`),
    enabled: range !== "custom" || Boolean(dateFrom && dateTo),
    retry: false,
  });

  const { data: pendingBills } = useQuery({
    queryKey: ["dashboard-pending-bills"],
    queryFn: () =>
      apiFetch<{ count: number; results: Booking[] }>(
        "/bookings/pending-bills/?billing_status=NOT_BILLED"
      ),
    retry: false,
  });

  const { data: recentBookings } = useQuery({
    queryKey: ["dashboard-recent-bookings"],
    queryFn: () => apiFetch<PaginatedResponse<Booking>>("/bookings/"),
    retry: false,
  });

  const revenueChartData =
    data?.charts?.revenue_trend?.map((d) => ({
      date: d.date,
      revenue: Number(d.revenue),
    })) || [];

  const expenseChartData =
    data?.charts?.expense_breakdown?.map((d) => ({
      category: d.category.replace(/_/g, " "),
      total: Number(d.total),
    })) || [];

  const bookingStatsData =
    data?.charts?.booking_stats?.map((d) => ({
      status: d.status.replace(/_/g, " "),
      count: d.count,
    })) || [];

  const paymentMethodsData =
    data?.charts?.payment_methods?.map((d) => ({
      method: d.method.replace(/_/g, " "),
      total: Number(d.total),
    })) || [];

  const totalGstCollected = gstReport?.summary?.total_gst
    ? gstReport.summary.total_gst
    : (
        Number(gstReport?.summary?.cgst_total || 0) +
        Number(gstReport?.summary?.sgst_total || 0) +
        Number(gstReport?.summary?.igst_total || 0)
      ).toFixed(2);

  return (
    <div className="space-y-6">
      <PageHeader
        featured
        title={t("dashboard.title")}
        subtitle={t("dashboard.subtitle")}
        actions={
          <>
            <select
              value={range}
              onChange={(e) => setRange(e.target.value)}
              aria-label="Date range"
              className="hero-select h-10 rounded-[var(--radius-pill)] border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-4 text-sm text-[var(--text-primary)] focus:border-[var(--accent-primary)] focus:outline-none"
            >
              <option value="today">Today</option>
              <option value="yesterday">Yesterday</option>
              <option value="week">This Week</option>
              <option value="month">This Month</option>
              <option value="fy">This Financial Year</option>
              <option value="custom">Custom Range</option>
            </select>

            {range === "custom" && (
              <>
                <input
                  type="date"
                  value={dateFrom}
                  onChange={(e) => setDateFrom(e.target.value)}
                  aria-label="From date"
                  className="h-10 rounded-[var(--radius-pill)] border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3.5 text-sm text-[var(--text-primary)] focus:border-[var(--accent-primary)] focus:outline-none"
                />
                <input
                  type="date"
                  value={dateTo}
                  onChange={(e) => setDateTo(e.target.value)}
                  aria-label="To date"
                  className="h-10 rounded-[var(--radius-pill)] border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3.5 text-sm text-[var(--text-primary)] focus:border-[var(--accent-primary)] focus:outline-none"
                />
              </>
            )}

            <Link to="/bookings/new">
              <SecondaryButton className="hero-action-secondary">
                <CalendarCheck className="h-4 w-4" />
                {t("dashboard.newBooking")}
              </SecondaryButton>
            </Link>

            <Link to="/quick-bill">
              <PrimaryButton className="hero-action-primary">
                <Plus className="h-4 w-4" />
                {t("dashboard.quickBill")}
              </PrimaryButton>
            </Link>
          </>
        }
      />

      {isLoading && <LoadingSkeleton cards={6} rows={4} />}

      {isError && (
        <div className="ds-card border-red-200 bg-red-50/70 p-4 flex items-center gap-2.5 text-sm text-red-700">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {(error as Error).message}
        </div>
      )}

      {data && (
        <>
          {/* 6 Summary KPI Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            <DashboardCard
              label="Total Revenue"
              value={`₹${data.kpis.period_invoiced_revenue}`}
              subtitle={`Today: ₹${data.kpis.today_revenue}`}
              icon={<IndianRupee className="h-4 w-4" />}
              accent="primary"
            />
            <DashboardCard
              label="Total Bookings"
              value={data.kpis.total_bookings}
              subtitle={`Upcoming: ${data.kpis.upcoming_bookings}`}
              icon={<CalendarCheck className="h-4 w-4" />}
            />
            <DashboardCard
              label="Total Invoices"
              value={data.kpis.total_invoices}
              subtitle={`Paid: ${data.kpis.paid_invoices ?? 0} • Pending: ${data.kpis.pending_invoices ?? 0}`}
              icon={<FileText className="h-4 w-4" />}
            />
            <DashboardCard
              label="Awaiting Billing"
              value={data.kpis.bookings_awaiting_billing ?? 0}
              subtitle="Bookings ready to bill"
              icon={<ReceiptIndianRupee className="h-4 w-4" />}
              badge={
                (data.kpis.bookings_awaiting_billing ?? 0) > 0
                  ? `${data.kpis.bookings_awaiting_billing} pending`
                  : undefined
              }
            />
            <DashboardCard
              label="Outstanding"
              value={`₹${data.kpis.pending_customer_payments}`}
              subtitle={`Advances: ₹${data.kpis.total_advance_received}`}
              icon={<Clock className="h-4 w-4" />}
            />
            <DashboardCard
              label={t("dashboard.gstCollected")}
              value={`₹${totalGstCollected}`}
              subtitle={`Surplus: ₹${data.kpis.estimated_operating_surplus}`}
              icon={<ShieldCheck className="h-4 w-4" />}
              accent="success"
            />
          </div>

          {/* Owner Daily Summary Card (PDF p.2 Screen 6) */}
          {data.today_summary && (
            <section className="ds-card p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4 border-[var(--accent-primary)]/25 bg-[var(--accent-soft)]/25">
              <div>
                <h2 className="text-sm font-bold text-[var(--text-primary)]">{t("easy.ownerToday")}</h2>
                <p className="text-xs text-[var(--text-secondary)]">{data.today_summary.date}</p>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-5 gap-4 text-xs flex-1 lg:max-w-3xl">
                <div>
                  <span className="text-[var(--text-secondary)] block">{t("easy.todayBills")}</span>
                  <span className="font-bold text-sm text-[var(--text-primary)]">₹{data.today_summary.invoiced_total}</span>
                </div>
                <div>
                  <span className="text-[var(--text-secondary)] block">{t("easy.cash")}</span>
                  <span className="font-bold text-sm text-[var(--accent-success)]">₹{data.today_summary.cash_collected}</span>
                </div>
                <div>
                  <span className="text-[var(--text-secondary)] block">{t("easy.upiBank")}</span>
                  <span className="font-bold text-sm text-[var(--accent-success)]">₹{data.today_summary.upi_bank_collected}</span>
                </div>
                <div>
                  <span className="text-[var(--text-secondary)] block">{t("easy.expenses")}</span>
                  <span className="font-bold text-sm text-red-700">₹{data.today_summary.expenses_total}</span>
                </div>
                <div>
                  <span className="text-[var(--text-secondary)] block">{t("easy.profit")}</span>
                  <span className="font-bold text-sm text-[var(--accent-primary)]">₹{data.today_summary.estimated_profit}</span>
                </div>
              </div>
              <button
                type="button"
                onClick={() =>
                  void downloadAuthenticatedFile(
                    `/reports/export/?type=gst&export_format=xlsx&${params.toString()}`,
                    "eknath_gst_ca_report.xlsx"
                  )
                }
                className="h-10 px-4 rounded-[var(--radius-pill)] bg-[#1D4ED8] text-white text-xs font-bold hover:brightness-105 transition shrink-0"
              >
                {t("easy.gstExcel")}
              </button>
            </section>
          )}

          {/* Primary Charts Row */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <section className="ds-card p-6">
              <div className="mb-4">
                <h2 className="text-base font-semibold text-[var(--text-primary)]">
                  Revenue Overview
                </h2>
                <p className="text-xs text-[var(--text-secondary)]">
                  Invoiced revenue across selected period
                </p>
              </div>
              {revenueChartData.length === 0 ? (
                <EmptyState
                  title="No revenue data"
                  description="No invoiced revenue recorded for the selected date range."
                />
              ) : (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={revenueChartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#ECEEF2" vertical={false} />
                      <XAxis
                        dataKey="date"
                        tick={{ fontSize: 11, fill: "#6B7280" }}
                        axisLine={{ stroke: "#ECEEF2" }}
                        tickLine={false}
                      />
                      <YAxis
                        tick={{ fontSize: 11, fill: "#6B7280" }}
                        axisLine={false}
                        tickLine={false}
                      />
                      <Tooltip contentStyle={TOOLTIP_STYLE} />
                      <Area
                        type="monotone"
                        dataKey="revenue"
                        stroke="#17634F"
                        strokeWidth={2.5}
                        fill="#DDEBDD"
                        fillOpacity={0.7}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              )}
            </section>

            <section className="ds-card p-6">
              <div className="mb-4">
                <h2 className="text-base font-semibold text-[var(--text-primary)]">
                  Bookings by Status
                </h2>
                <p className="text-xs text-[var(--text-secondary)]">
                  Distribution across reservation lifecycle
                </p>
              </div>
              {bookingStatsData.length === 0 ? (
                <EmptyState
                  title="No bookings in range"
                  description="Bookings created in this period will appear here."
                />
              ) : (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={bookingStatsData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#ECEEF2" vertical={false} />
                      <XAxis
                        dataKey="status"
                        tick={{ fontSize: 10, fill: "#6B7280" }}
                        axisLine={{ stroke: "#ECEEF2" }}
                        tickLine={false}
                      />
                      <YAxis
                        allowDecimals={false}
                        tick={{ fontSize: 11, fill: "#6B7280" }}
                        axisLine={false}
                        tickLine={false}
                      />
                      <Tooltip contentStyle={TOOLTIP_STYLE} />
                      <Bar dataKey="count" fill="#17634F" radius={[10, 10, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </section>
          </div>

          {/* Secondary Charts Row */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <section className="ds-card p-6">
              <div className="mb-4">
                <h2 className="text-base font-semibold text-[var(--text-primary)]">
                  Payment Methods Distribution
                </h2>
                <p className="text-xs text-[var(--text-secondary)]">
                  Collections breakdown by payment mode
                </p>
              </div>
              {paymentMethodsData.length === 0 ? (
                <EmptyState
                  title="No payment data"
                  description="Recorded payments will appear here by method."
                />
              ) : (
                <div className="h-60">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={paymentMethodsData}
                        dataKey="total"
                        nameKey="method"
                        cx="50%"
                        cy="50%"
                        innerRadius={55}
                        outerRadius={85}
                        paddingAngle={3}
                      >
                        {paymentMethodsData.map((_, idx) => (
                          <Cell
                            key={idx}
                            fill={CHART_COLORS[idx % CHART_COLORS.length]}
                          />
                        ))}
                      </Pie>
                      <Tooltip contentStyle={TOOLTIP_STYLE} />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              )}
            </section>

            <section className="ds-card p-6">
              <div className="mb-4">
                <h2 className="text-base font-semibold text-[var(--text-primary)]">
                  Expense Breakdown
                </h2>
                <p className="text-xs text-[var(--text-secondary)]">
                  Operational expenses by category
                </p>
              </div>
              {expenseChartData.length === 0 ? (
                <EmptyState
                  title="No expenses recorded"
                  description="Expenses logged during this period will appear here."
                />
              ) : (
                <div className="h-60">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={expenseChartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#ECEEF2" vertical={false} />
                      <XAxis
                        dataKey="category"
                        tick={{ fontSize: 10, fill: "#6B7280" }}
                        axisLine={{ stroke: "#ECEEF2" }}
                        tickLine={false}
                      />
                      <YAxis
                        tick={{ fontSize: 11, fill: "#6B7280" }}
                        axisLine={false}
                        tickLine={false}
                      />
                      <Tooltip contentStyle={TOOLTIP_STYLE} />
                      <Bar dataKey="total" fill="#789E53" radius={[10, 10, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </section>
          </div>

          {/* Operational Action Lists: Pending Billing & Recent Bookings */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <section className="ds-card p-6 space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-base font-semibold text-[var(--text-primary)]">
                    Pending Billing
                  </h2>
                  <p className="text-xs text-[var(--text-secondary)]">
                    Bookings ready for GST invoice generation
                  </p>
                </div>
                <Link
                  to="/invoices"
                  className="text-xs font-medium text-[var(--accent-primary)] hover:underline"
                >
                  Open Pending Bills
                </Link>
              </div>
              {!pendingBills || pendingBills.results.length === 0 ? (
                <EmptyState
                  title="All caught up"
                  description="No unbilled bookings awaiting invoice generation."
                />
              ) : (
                <div className="divide-y divide-[var(--border-subtle)] text-sm">
                  {pendingBills.results.slice(0, 5).map((b) => (
                    <div
                      key={b.id}
                      className="py-3 flex items-center justify-between gap-3"
                    >
                      <div className="min-w-0">
                        <Link
                          to={`/bookings/${b.id}`}
                          className="font-semibold text-[var(--text-primary)] hover:text-[var(--accent-primary)]"
                        >
                          {b.booking_reference}
                        </Link>
                        <p className="text-xs text-[var(--text-secondary)] truncate">
                          {b.customer_name} &bull; ₹{b.agreed_value}
                        </p>
                      </div>
                      <Link to={`/invoices/new?booking=${b.id}`}>
                        <PrimaryButton size="sm">
                          <FilePlus2 className="h-3.5 w-3.5" /> Bill
                        </PrimaryButton>
                      </Link>
                    </div>
                  ))}
                </div>
              )}
            </section>

            <section className="ds-card p-6 space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-base font-semibold text-[var(--text-primary)]">
                    Recent &amp; Upcoming Bookings
                  </h2>
                  <p className="text-xs text-[var(--text-secondary)]">
                    Latest reservations and check-in statuses
                  </p>
                </div>
                <Link
                  to="/bookings"
                  className="text-xs font-medium text-[var(--accent-primary)] hover:underline"
                >
                  View all
                </Link>
              </div>
              {!recentBookings || recentBookings.results.length === 0 ? (
                <EmptyState
                  title="No bookings yet"
                  description="Create your first reservation to see it here."
                />
              ) : (
                <div className="divide-y divide-[var(--border-subtle)] text-sm">
                  {recentBookings.results.slice(0, 5).map((b) => (
                    <div
                      key={b.id}
                      className="py-3 flex items-center justify-between gap-3"
                    >
                      <div className="min-w-0">
                        <Link
                          to={`/bookings/${b.id}`}
                          className="font-semibold text-[var(--text-primary)] hover:text-[var(--accent-primary)]"
                        >
                          {b.booking_reference}
                        </Link>
                        <p className="text-xs text-[var(--text-secondary)] truncate">
                          {b.customer_name} &bull; {new Date(b.start_datetime).toLocaleDateString()}
                        </p>
                      </div>
                      <StatusBadge status={b.status} />
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>

          {/* Recent Invoices & Recent Payments */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <section className="ds-card p-6 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold text-[var(--text-primary)]">
                  Recent Invoices
                </h2>
                <Link
                  to="/invoices"
                  className="text-xs font-medium text-[var(--accent-primary)] hover:underline"
                >
                  View all
                </Link>
              </div>
              {data.recent_invoices.length === 0 ? (
                <EmptyState
                  title="No issued invoices yet"
                  description="Create your first GST invoice from Quick Bill."
                />
              ) : (
                <div className="divide-y divide-[var(--border-subtle)] text-sm">
                  {data.recent_invoices.map((inv) => (
                    <div
                      key={inv.id}
                      className="py-3 flex items-center justify-between gap-3"
                    >
                      <div className="min-w-0">
                        <Link
                          to={`/invoices/${inv.id}`}
                          className="font-semibold text-[var(--text-primary)] hover:text-[var(--accent-primary)] transition"
                        >
                          {inv.invoice_number}
                        </Link>
                        <p className="text-xs text-[var(--text-secondary)] truncate">
                          {inv.customer_name}
                        </p>
                      </div>
                      <div className="text-right shrink-0 space-y-1">
                        <p className="font-semibold text-[var(--text-primary)]">
                          ₹{inv.grand_total}
                        </p>
                        <StatusBadge status={inv.status} />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>

            <section className="ds-card p-6 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold text-[var(--text-primary)]">
                  Recent Payment Activity
                </h2>
                <Link
                  to="/payments"
                  className="text-xs font-medium text-[var(--accent-primary)] hover:underline"
                >
                  View all
                </Link>
              </div>
              {data.recent_payments.length === 0 ? (
                <EmptyState
                  title="No payments recorded yet"
                  description="Customer payments and advances will appear here."
                />
              ) : (
                <div className="divide-y divide-[var(--border-subtle)] text-sm">
                  {data.recent_payments.map((p) => (
                    <div
                      key={p.id}
                      className="py-3 flex items-center justify-between gap-3"
                    >
                      <div className="min-w-0">
                        <p className="font-semibold text-[var(--text-primary)]">
                          {p.payment_reference}
                        </p>
                        <p className="text-xs text-[var(--text-secondary)] truncate">
                          {p.customer_name}
                        </p>
                      </div>
                      <div className="text-right shrink-0">
                        <p className="font-semibold text-[var(--accent-success)]">
                          ₹{p.amount}
                        </p>
                        <p className="text-xs text-[var(--text-secondary)]">
                          {p.payment_method.replace(/_/g, " ")}
                        </p>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>
        </>
      )}
    </div>
  );
}

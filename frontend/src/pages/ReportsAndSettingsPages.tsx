import { useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, Calendar, FileDown, Printer, ShieldCheck, Tags, Users } from "lucide-react";
import { Link } from "react-router-dom";
import { apiFetch, downloadAuthenticatedFile, type PaginatedResponse, type ServiceCategoryRecord } from "../lib/api";
import { GSTRateManager } from "../components/GSTRateManager";
import { HealthPage } from "./HealthPage";
import { InvoiceCustomizationPanel } from "../components/InvoiceCustomizationPanel";
import { CalendarReport } from "../components/CalendarReport";
import { PageHeader, PrimaryButton, SecondaryButton } from "../components/ui";
import { StatusBadge } from "../components/StatusBadge";

interface FinancialReport {
  accounting_note: string;
  summary: Record<string, string>;
  collection_summary: { payment_method: string; total: string }[];
}

interface GSTReport {
  summary: Record<string, string>;
  hsn_sac_summary: {
    sac_code: string;
    quantity: string;
    taxable_value: string;
    cgst_amount: string;
    sgst_amount: string;
    igst_amount: string;
    total: string;
  }[];
  category_wise_gst: {
    category: string;
    taxable_value: string;
    cgst_amount: string;
    sgst_amount: string;
    igst_amount: string;
    total_gst: string;
  }[];
  monthly_gst_summary: {
    month: string;
    taxable_sales: string;
    cgst: string;
    sgst: string;
    igst: string;
    grand_total: string;
  }[];
  invoice_wise_breakdown: {
    id: number;
    invoice_number: string;
    invoice_type: string;
    invoice_date: string;
    customer_name: string;
    taxable_amount: string;
    cgst_amount: string;
    sgst_amount: string;
    igst_amount: string;
    grand_total: string;
  }[];
}

interface OperationalReport {
  occupancy: Record<string, number>;
  service_wise_revenue: {
    service: string;
    quantity: string;
    taxable_revenue: string;
    total_revenue: string;
  }[];
}

interface GSTRuleRow {
  id: number;
  configuration: number;
  configuration_code: string;
  configuration_name: string;
  sac_code: string;
  version_number: number;
  gst_rate: string;
  cgst_rate: string;
  sgst_rate: string;
  igst_rate: string;
  itc_eligible: boolean;
  effective_from: string;
  effective_until: string | null;
  approval_status: string;
  applicability_conditions: string;
}

export function ReportsPage() {
  const [tab, setTab] = useState<"calendar" | "financial" | "gst" | "operational">("calendar");
  const [range, setRange] = useState("month");
  const [dateFrom, setDateFrom] = useState(() => {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-01`;
  });
  const [dateTo, setDateTo] = useState(() => new Date().toISOString().slice(0, 10));
  const [filterCategory, setFilterCategory] = useState("");
  const [filterItemCode, setFilterItemCode] = useState("");
  const [filterPaymentStatus, setFilterPaymentStatus] = useState("");
  const [filterInvoiceStatus, setFilterInvoiceStatus] = useState("");

  const { data: categories } = useQuery({
    queryKey: ["report-categories"],
    queryFn: () => apiFetch<PaginatedResponse<ServiceCategoryRecord>>("/gst/categories/?is_active=true"),
  });

  const rangeQuery =
    range === "custom"
      ? `range=custom&date_from=${dateFrom}&date_to=${dateTo}`
      : `range=${range}`;

  const { data: fin } = useQuery({
    queryKey: ["report-financial", range, dateFrom, dateTo],
    queryFn: () => apiFetch<FinancialReport>(`/reports/financial/?${rangeQuery}`),
    enabled: tab === "financial",
  });

  const { data: gst } = useQuery({
    queryKey: ["report-gst", range, dateFrom, dateTo],
    queryFn: () => apiFetch<GSTReport>(`/reports/gst/?${rangeQuery}`),
    enabled: tab === "gst",
  });

  const { data: ops } = useQuery({
    queryKey: ["report-operational", range, dateFrom, dateTo],
    queryFn: () => apiFetch<OperationalReport>(`/reports/operational/?${rangeQuery}`),
    enabled: tab === "operational",
  });

  const exportPath = (fmt: string) => {
    const exportType = tab === "calendar" ? "financial" : tab;
    return `/reports/export/?type=${exportType}&export_format=${fmt}&${rangeQuery}`;
  };

  const exportLabel = range === "custom" ? `${dateFrom}_to_${dateTo}` : range;

  return (
    <div className="space-y-6">
      <div className="print:hidden space-y-3">
        <PageHeader
          title="Reports & Analytics"
          subtitle="Financial, GST (CGST/SGST/IGST/SAC/ITC), and Operational reports with export."
          actions={
            <>
              <select
                value={range}
                onChange={(e) => setRange(e.target.value)}
                className="h-10 rounded-[var(--radius-pill)] border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-4 text-sm text-[var(--text-primary)] focus:border-[var(--accent-primary)] focus:outline-none"
              >
                <option value="today">Today</option>
                <option value="week">This Week</option>
                <option value="month">This Month</option>
                <option value="fy">This Financial Year</option>
                <option value="custom">Custom Calendar</option>
              </select>
              <SecondaryButton
                size="sm"
                onClick={() => setRange(range === "custom" ? "month" : "custom")}
              >
                <Calendar className="h-3.5 w-3.5" /> {range === "custom" ? "Hide Calendar" : "Calendar"}
              </SecondaryButton>
              <SecondaryButton
                size="sm"
                onClick={() =>
                  downloadAuthenticatedFile(exportPath("csv"), `${tab}_report_${exportLabel}.csv`)
                }
              >
                <FileDown className="h-3.5 w-3.5" /> CSV
              </SecondaryButton>
              <SecondaryButton
                size="sm"
                onClick={() =>
                  downloadAuthenticatedFile(exportPath("xlsx"), `${tab}_report_${exportLabel}.xlsx`)
                }
              >
                <FileDown className="h-3.5 w-3.5" /> Excel
              </SecondaryButton>
              <SecondaryButton
                size="sm"
                onClick={() =>
                  downloadAuthenticatedFile(exportPath("pdf"), `${tab}_report_${exportLabel}.pdf`)
                }
              >
                <FileDown className="h-3.5 w-3.5" /> PDF
              </SecondaryButton>
              <PrimaryButton size="sm" onClick={() => window.print()}>
                <Printer className="h-3.5 w-3.5" /> Print
              </PrimaryButton>
            </>
          }
        />

        {range === "custom" && (
          <div className="ds-card px-4 py-3 flex flex-wrap items-center gap-3 text-sm">
            <span className="inline-flex items-center gap-1.5 font-medium text-[var(--text-primary)]">
              <Calendar className="h-4 w-4 text-[var(--accent-primary)]" />
              Select Date Range:
            </span>
            <label className="inline-flex items-center gap-2 text-xs text-[var(--text-secondary)]">
              <span>From</span>
              <input
                type="date"
                value={dateFrom}
                max={dateTo}
                onChange={(e) => setDateFrom(e.target.value)}
                className="ds-input py-1.5 px-3 text-xs"
              />
            </label>
            <label className="inline-flex items-center gap-2 text-xs text-[var(--text-secondary)]">
              <span>To</span>
              <input
                type="date"
                value={dateTo}
                min={dateFrom}
                onChange={(e) => setDateTo(e.target.value)}
                className="ds-input py-1.5 px-3 text-xs"
              />
            </label>
          </div>
        )}
      </div>

      <div className="inline-flex flex-wrap rounded-[var(--radius-pill)] border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-1 print:hidden">
        {(["calendar", "financial", "gst", "operational"] as const).map((t) => (
          <button
            key={t}
            type="button"
            onClick={() => setTab(t)}
            className={`px-4 py-1.5 text-sm font-medium rounded-[var(--radius-pill)] capitalize transition ${
              tab === t
                ? "bg-[var(--accent-primary)] text-white"
                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            {t === "gst" ? "GST Summary" : t === "calendar" ? "Calendar Report" : t}
          </button>
        ))}
      </div>

      {tab === "calendar" && (
        <div className="space-y-4">
          <div className="ds-card p-4 grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3 print:hidden">
            <select
              value={filterCategory}
              onChange={(e) => setFilterCategory(e.target.value)}
              className="ds-input py-1.5 text-xs"
            >
              <option value="">All Service Categories</option>
              {(categories?.results || []).map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
            <input
              type="text"
              value={filterItemCode}
              onChange={(e) => setFilterItemCode(e.target.value)}
              placeholder="Filter by Item / SAC Code..."
              className="ds-input py-1.5 text-xs font-mono"
            />
            <select
              value={filterPaymentStatus}
              onChange={(e) => setFilterPaymentStatus(e.target.value)}
              className="ds-input py-1.5 text-xs"
            >
              <option value="">All Payment Statuses</option>
              <option value="PAID">Paid</option>
              <option value="PARTIAL">Partial</option>
              <option value="UNPAID">Unpaid</option>
            </select>
            <select
              value={filterInvoiceStatus}
              onChange={(e) => setFilterInvoiceStatus(e.target.value)}
              className="ds-input py-1.5 text-xs"
            >
              <option value="">All Invoice Statuses</option>
              <option value="DRAFT">Draft</option>
              <option value="ISSUED">Issued</option>
              <option value="PARTIALLY_PAID">Partially Paid</option>
              <option value="PAID">Paid</option>
              <option value="CANCELLED">Cancelled</option>
            </select>
          </div>
          <CalendarReport
            serviceCategory={filterCategory}
            itemCode={filterItemCode}
            paymentStatus={filterPaymentStatus}
            invoiceStatus={filterInvoiceStatus}
          />
        </div>
      )}

      {tab === "financial" && fin && (
        <section className="ds-card p-6 space-y-5">
          <p className="text-xs text-[var(--text-primary)] bg-[var(--accent-soft)]/50 border border-[var(--accent-primary)]/25 rounded-2xl p-3">
            {fin.accounting_note}
          </p>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
            {Object.entries(fin.summary).map(([k, v]) => (
              <div
                key={k}
                className="rounded-2xl border border-[var(--border-subtle)] p-4 bg-[var(--bg-canvas)]/40"
              >
                <p className="text-[11px] font-medium text-[var(--text-secondary)] uppercase">
                  {k.replace(/_/g, " ")}
                </p>
                <p className="text-lg font-bold text-[var(--text-primary)] mt-1">₹{v}</p>
              </div>
            ))}
          </div>
        </section>
      )}

      {tab === "gst" && gst && (
        <section className="ds-card p-6 space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-[var(--accent-soft)] p-4 print:hidden">
            <div>
              <h2 className="font-semibold">GST report</h2>
              <p className="text-sm text-[var(--text-secondary)]">Amounts come from finalized invoices. Manage future rates here; existing invoices retain their saved tax.</p>
            </div>
            <GSTRateManager />
          </div>
          {gst.invoice_wise_breakdown.some(inv => Number(inv.taxable_amount) > 0 && Number(inv.cgst_amount) === 0 && Number(inv.sgst_amount) === 0 && Number(inv.igst_amount) === 0) && (
            <div role="status" className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900 print:hidden">
              <strong>Zero GST recorded on some invoices.</strong> These amounts are saved on the issued invoices. Review their service and tax details with your accountant. Updating GST rates affects future billing.
            </div>
          )}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
            {Object.entries(gst.summary).map(([k, v]) => (
              <div
                key={k}
                className="rounded-2xl border border-[var(--border-subtle)] p-4 bg-[var(--bg-canvas)]/40"
              >
                <p className="text-[11px] font-medium text-[var(--text-secondary)] uppercase">
                  {k.replace(/_/g, " ")}
                </p>
                <p className="text-lg font-bold text-[var(--accent-primary)] mt-1">₹{v}</p>
              </div>
            ))}
          </div>

          <div className="overflow-x-auto">
            <h2 className="text-sm font-semibold text-[var(--text-primary)] mb-3">
              GST Collected by Service Category
            </h2>
            <table className="w-full text-sm text-left">
              <thead>
                <tr className="border-b border-[var(--border-subtle)] text-[11px] uppercase tracking-wider text-[var(--text-secondary)]">
                  <th className="py-2.5">Category</th>
                  <th className="py-2.5 text-right">Taxable</th>
                  <th className="py-2.5 text-right">CGST</th>
                  <th className="py-2.5 text-right">SGST</th>
                  <th className="py-2.5 text-right">IGST</th>
                  <th className="py-2.5 text-right">Total GST</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {gst.category_wise_gst.map((r) => (
                  <tr key={r.category}>
                    <td className="py-2.5 font-medium">{r.category}</td>
                    <td className="py-2.5 text-right">₹{r.taxable_value}</td>
                    <td className="py-2.5 text-right">₹{r.cgst_amount}</td>
                    <td className="py-2.5 text-right">₹{r.sgst_amount}</td>
                    <td className="py-2.5 text-right">₹{r.igst_amount}</td>
                    <td className="py-2.5 text-right font-semibold">₹{r.total_gst}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="overflow-x-auto">
            <h2 className="text-sm font-semibold text-[var(--text-primary)] mb-3">
              HSN / SAC Summary
            </h2>
            <table className="w-full text-sm text-left">
              <thead>
                <tr className="border-b border-[var(--border-subtle)] text-[11px] uppercase tracking-wider text-[var(--text-secondary)]">
                  <th className="py-2.5">SAC</th>
                  <th className="py-2.5 text-right">Qty</th>
                  <th className="py-2.5 text-right">Taxable</th>
                  <th className="py-2.5 text-right">CGST</th>
                  <th className="py-2.5 text-right">SGST</th>
                  <th className="py-2.5 text-right">IGST</th>
                  <th className="py-2.5 text-right">Total</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {gst.hsn_sac_summary.map((r) => (
                  <tr key={r.sac_code}>
                    <td className="py-2.5 font-mono text-xs">{r.sac_code}</td>
                    <td className="py-2.5 text-right">{r.quantity}</td>
                    <td className="py-2.5 text-right">₹{r.taxable_value}</td>
                    <td className="py-2.5 text-right">₹{r.cgst_amount}</td>
                    <td className="py-2.5 text-right">₹{r.sgst_amount}</td>
                    <td className="py-2.5 text-right">₹{r.igst_amount}</td>
                    <td className="py-2.5 text-right font-semibold">₹{r.total}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="overflow-x-auto">
            <h2 className="text-sm font-semibold text-[var(--text-primary)] mb-3">
              Invoice-Wise GST Breakdown
            </h2>
            <table className="w-full text-sm text-left">
              <thead>
                <tr className="border-b border-[var(--border-subtle)] text-[11px] uppercase tracking-wider text-[var(--text-secondary)]">
                  <th className="py-2.5">Invoice #</th>
                  <th className="py-2.5">Date</th>
                  <th className="py-2.5">Customer</th>
                  <th className="py-2.5 text-right">Taxable</th>
                  <th className="py-2.5 text-right">CGST</th>
                  <th className="py-2.5 text-right">SGST</th>
                  <th className="py-2.5 text-right">IGST</th>
                  <th className="py-2.5 text-right">Grand Total</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {gst.invoice_wise_breakdown.map((inv) => (
                  <tr key={inv.id}>
                    <td className="py-2.5 font-semibold text-[var(--accent-primary)]">
                      <Link to={`/invoices/${inv.id}`} className="underline-offset-2 hover:underline">{inv.invoice_number}</Link>
                    </td>
                    <td className="py-2.5 text-xs text-[var(--text-secondary)]">
                      {inv.invoice_date}
                    </td>
                    <td className="py-2.5">{inv.customer_name}</td>
                    <td className="py-2.5 text-right">₹{inv.taxable_amount}</td>
                    <td className="py-2.5 text-right">₹{inv.cgst_amount}</td>
                    <td className="py-2.5 text-right">₹{inv.sgst_amount}</td>
                    <td className="py-2.5 text-right">₹{inv.igst_amount}</td>
                    <td className="py-2.5 text-right font-semibold">₹{inv.grand_total}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {tab === "operational" && ops && (
        <section className="ds-card p-6 space-y-6">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
            {Object.entries(ops.occupancy).map(([k, v]) => (
              <div
                key={k}
                className="rounded-2xl border border-[var(--border-subtle)] p-4 bg-[var(--bg-canvas)]/40"
              >
                <p className="text-[11px] font-medium text-[var(--text-secondary)] uppercase">
                  {k.replace(/_/g, " ")}
                </p>
                <p className="text-lg font-bold text-[var(--text-primary)] mt-1">{v}</p>
              </div>
            ))}
          </div>
          <div className="overflow-x-auto">
            <h2 className="text-sm font-semibold text-[var(--text-primary)] mb-3">
              Service-Wise Revenue
            </h2>
            <table className="w-full text-sm text-left">
              <thead>
                <tr className="border-b border-[var(--border-subtle)] text-[11px] uppercase tracking-wider text-[var(--text-secondary)]">
                  <th className="py-2.5">Service</th>
                  <th className="py-2.5 text-right">Qty</th>
                  <th className="py-2.5 text-right">Taxable</th>
                  <th className="py-2.5 text-right">Total</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {ops.service_wise_revenue.map((r) => (
                  <tr key={r.service}>
                    <td className="py-2.5 font-medium">{r.service}</td>
                    <td className="py-2.5 text-right">{r.quantity}</td>
                    <td className="py-2.5 text-right">₹{r.taxable_revenue}</td>
                    <td className="py-2.5 text-right font-semibold">₹{r.total_revenue}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}

interface BusinessProfileRow {
  id: number;
  business_name: string;
  legal_entity_name: string;
  gstin: string;
  address: string;
  contact_number: string;
  email: string;
  is_active: boolean;
}

interface UserRow {
  id: number;
  email: string;
  first_name: string;
  last_name: string;
  role_name: string | null;
  role_code: string | null;
  is_active: boolean;
}

export function SettingsPage() {
  const queryClient = useQueryClient();
  const [activeTab, setActiveTab] = useState<
    "invoice" | "business" | "gst" | "categories" | "users" | "health"
  >("invoice");
  const [error, setError] = useState("");
  const [cfgCode, setCfgCode] = useState("");
  const [cfgName, setCfgName] = useState("");
  const [cfgSac, setCfgSac] = useState("");

  const { data: rules } = useQuery({
    queryKey: ["gst-rules"],
    queryFn: () => apiFetch<PaginatedResponse<GSTRuleRow>>("/gst/rule-versions/"),
    enabled: activeTab === "gst",
  });

  const { data: profiles } = useQuery({
    queryKey: ["business-profiles"],
    queryFn: () => apiFetch<PaginatedResponse<BusinessProfileRow>>("/business-profiles/"),
    enabled: activeTab === "business",
  });

  const { data: usersData } = useQuery({
    queryKey: ["settings-users"],
    queryFn: () => apiFetch<PaginatedResponse<UserRow>>("/users/"),
    enabled: activeTab === "users",
  });

  const handleApprove = async (ruleId: number) => {
    const reference = window.prompt("Enter the notification or legal reference reviewed by your CA.");
    if (!reference?.trim()) return;
    if (!window.confirm("Confirm your CA has verified this rule, its applicability and ITC conditions.")) return;
    setError("");
    try {
      await apiFetch(`/gst/rule-versions/${ruleId}/approve/`, {
        method: "POST",
        body: JSON.stringify({ verified_by_ca: true, legal_reference: reference.trim() }),
      });
      queryClient.invalidateQueries({ queryKey: ["gst-rules"] });
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleCreateConfig = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await apiFetch("/gst/configurations/", {
        method: "POST",
        body: JSON.stringify({ code: cfgCode, name: cfgName, sac_code: cfgSac }),
      });
      setCfgCode("");
      setCfgName("");
      setCfgSac("");
      queryClient.invalidateQueries({ queryKey: ["gst-rules"] });
    } catch (err) {
      setError((err as Error).message);
    }
  };

  return (
    <div className="space-y-6">
      <div className="print:hidden space-y-4">
        <PageHeader
          title="Settings"
          subtitle="Configure invoice branding & layout, GST compliance rules, and system health."
        />

        <div className="inline-flex flex-wrap rounded-[var(--radius-pill)] border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-1 gap-1">
          {(
            [
              { id: "invoice", label: "Invoice Customization" },
              { id: "business", label: "Business Profile" },
              { id: "gst", label: "GST Configuration" },
              { id: "categories", label: "Categories & Photos" },
              { id: "users", label: "User Management" },
              { id: "health", label: "System Health" },
            ] as const
          ).map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => setActiveTab(t.id)}
              className={`px-4 py-2 text-xs sm:text-sm font-semibold rounded-[var(--radius-pill)] transition ${
                activeTab === t.id
                  ? "bg-[var(--accent-primary)] text-white"
                  : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="ds-card border-red-200 bg-red-50/70 p-4 text-sm text-red-700 print:hidden">
          {error}
        </div>
      )}

      {activeTab === "invoice" && <InvoiceCustomizationPanel />}

      {activeTab === "business" && (
        <section className="ds-card p-6 space-y-4 print:hidden">
          <div className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-full bg-[var(--accent-soft)] text-[var(--accent-primary)] flex items-center justify-center">
              <Building2 className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-[var(--text-primary)]">
                Business Profile
              </h2>
              <p className="text-xs text-[var(--text-secondary)]">
                Registered GST entity details used across invoices and statutory reports.
              </p>
            </div>
          </div>
          {profiles?.results.map((bp) => (
            <div
              key={bp.id}
              className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-canvas)]/40 p-5 grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm"
            >
              <div>
                <p className="text-xs text-[var(--text-secondary)]">Business Name</p>
                <p className="font-semibold text-[var(--text-primary)]">{bp.business_name}</p>
              </div>
              <div>
                <p className="text-xs text-[var(--text-secondary)]">Legal Entity</p>
                <p className="font-semibold text-[var(--text-primary)]">{bp.legal_entity_name}</p>
              </div>
              <div>
                <p className="text-xs text-[var(--text-secondary)]">GSTIN</p>
                <p className="font-mono font-semibold text-[var(--accent-primary)]">{bp.gstin}</p>
              </div>
              <div>
                <p className="text-xs text-[var(--text-secondary)]">Contact</p>
                <p className="font-medium text-[var(--text-primary)]">{bp.contact_number}</p>
              </div>
              <div className="sm:col-span-2">
                <p className="text-xs text-[var(--text-secondary)]">Address</p>
                <p className="text-[var(--text-primary)]">{bp.address}</p>
              </div>
            </div>
          ))}
        </section>
      )}

      {activeTab === "categories" && (
        <section className="ds-card p-6 space-y-4 print:hidden">
          <div className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-2.5">
              <div className="h-9 w-9 rounded-full bg-[var(--accent-soft)] text-[var(--accent-primary)] flex items-center justify-center">
                <Tags className="h-4 w-4" />
              </div>
              <div>
                <h2 className="text-base font-semibold text-[var(--text-primary)]">
                  Service Categories &amp; Photo Management
                </h2>
                <p className="text-xs text-[var(--text-secondary)]">
                  Manage uploaded resort photographs, gallery assignments, starting prices, and base rates.
                </p>
              </div>
            </div>
            <Link to="/services">
              <PrimaryButton size="sm">Open Services &amp; Photos</PrimaryButton>
            </Link>
          </div>
        </section>
      )}

      {activeTab === "users" && (
        <section className="ds-card p-6 space-y-4 print:hidden">
          <div className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-full bg-[var(--accent-soft)] text-[var(--accent-primary)] flex items-center justify-center">
              <Users className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-[var(--text-primary)]">
                User Management &amp; Roles
              </h2>
              <p className="text-xs text-[var(--text-secondary)]">
                Staff, manager, accountant, and administrator accounts.
              </p>
            </div>
          </div>
          {usersData && (
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead>
                  <tr className="border-b border-[var(--border-subtle)] text-[11px] uppercase tracking-wider text-[var(--text-secondary)]">
                    <th className="py-3">Email</th>
                    <th className="py-3">Name</th>
                    <th className="py-3">Role</th>
                    <th className="py-3 text-right">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {usersData.results.map((u) => (
                    <tr key={u.id}>
                      <td className="py-3 font-medium text-[var(--text-primary)]">{u.email}</td>
                      <td className="py-3 text-[var(--text-secondary)]">
                        {[u.first_name, u.last_name].filter(Boolean).join(" ") || "-"}
                      </td>
                      <td className="py-3 text-xs">{u.role_name || u.role_code || "-"}</td>
                      <td className="py-3 text-right">
                        <StatusBadge status={u.is_active ? "ACTIVE" : "INACTIVE"} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      {activeTab === "gst" && (
        <section className="ds-card p-6 space-y-5 print:hidden">
        <div className="flex items-center gap-2.5">
          <div className="h-9 w-9 rounded-full bg-[var(--accent-soft)] text-[var(--accent-primary)] flex items-center justify-center">
            <ShieldCheck className="h-4 w-4" />
          </div>
          <h2 className="text-base font-semibold text-[var(--text-primary)]">
            GST Rules &amp; Compliance Approval
          </h2>
          <GSTRateManager />
        </div>

        <form onSubmit={handleCreateConfig} className="grid grid-cols-1 md:grid-cols-4 gap-3">
          <input
            required
            placeholder="Category Code"
            value={cfgCode}
            onChange={(e) => setCfgCode(e.target.value.toUpperCase())}
            className="ds-input"
          />
          <input
            required
            placeholder="Category Name"
            value={cfgName}
            onChange={(e) => setCfgName(e.target.value)}
            className="ds-input"
          />
          <input
            required
            placeholder="SAC Code"
            value={cfgSac}
            onChange={(e) => setCfgSac(e.target.value)}
            className="ds-input"
          />
          <PrimaryButton type="submit">+ Add GST Category</PrimaryButton>
        </form>

        {rules && rules.results.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead>
                <tr className="border-b border-[var(--border-subtle)] text-[11px] uppercase tracking-wider text-[var(--text-secondary)]">
                  <th className="py-3">Category</th>
                  <th className="py-3">SAC</th>
                  <th className="py-3 text-right">GST %</th>
                  <th className="py-3">ITC</th>
                  <th className="py-3">Effective From</th>
                  <th className="py-3">Status</th>
                  <th className="py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {rules.results.map((r) => (
                  <tr key={r.id}>
                    <td className="py-3 font-medium text-[var(--text-primary)]">
                      {r.configuration_name}
                    </td>
                    <td className="py-3 font-mono text-xs text-[var(--text-secondary)]">
                      {r.sac_code}
                    </td>
                    <td className="py-3 text-right font-semibold">{r.gst_rate}%</td>
                    <td className="py-3 text-xs text-[var(--text-secondary)]">
                      {r.itc_eligible ? "Eligible" : "Restricted"}
                    </td>
                    <td className="py-3 text-xs text-[var(--text-secondary)]">
                      {r.effective_from}
                    </td>
                    <td className="py-3">
                      <StatusBadge status={r.approval_status} />
                    </td>
                    <td className="py-3 text-right">
                      {r.approval_status !== "APPROVED" && r.approval_status !== "RETIRED" && (
                        <button
                          type="button"
                          onClick={() => handleApprove(r.id)}
                          className="text-xs font-semibold text-[var(--accent-primary)] hover:underline"
                        >
                          Approve (CA Verified)
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        </section>
      )}

      {activeTab === "health" && (
        <div className="print:hidden">
          <HealthPage />
        </div>
      )}
    </div>
  );
}

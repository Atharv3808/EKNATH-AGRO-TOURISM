import { useState } from "react";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { Copy, FileDown, FilePlus2, Plus, Search } from "lucide-react";
import {
  apiFetch,
  downloadAuthenticatedFile,
  type Booking,
  type Invoice,
  type PaginatedResponse,
  type ServiceCategoryRecord,
} from "../lib/api";
import {
  DataTable,
  ListPagination,
  EmptyState,
  LoadingSkeleton,
  PageHeader,
  PrimaryButton,
  SecondaryButton,
  type DataTableColumn,
} from "../components/ui";
import { StatusBadge } from "../components/StatusBadge";

export function InvoicesPage() {
  const [tab, setTab] = useState<"pending" | "invoices" | "outstanding">("pending");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [pendingPage, setPendingPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState("");

  // Pending bills filters
  const [pendingSearch, setPendingSearch] = useState("");
  const [billingStatusFilter, setBillingStatusFilter] = useState("");
  const [paymentStatusFilter, setPaymentStatusFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [actionError, setActionError] = useState("");

  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const params = new URLSearchParams({ page: String(page) });
  if (tab === "outstanding") params.set("outstanding", "true");
  if (search) params.set("search", search);
  if (statusFilter) params.set("status", statusFilter);

  const { data, isLoading, isError, error } = useQuery({
    placeholderData: keepPreviousData,
    queryKey: ["invoices", search, statusFilter, tab, page],
    queryFn: () => apiFetch<PaginatedResponse<Invoice>>(`/invoices/?${params.toString()}`),
    enabled: tab === "invoices" || tab === "outstanding",
  });

  const pendingParams = new URLSearchParams();
  if (pendingSearch) pendingParams.set("search", pendingSearch);
  if (billingStatusFilter) pendingParams.set("billing_status", billingStatusFilter);
  if (paymentStatusFilter) pendingParams.set("payment_status", paymentStatusFilter);
  if (categoryFilter) pendingParams.set("category", categoryFilter);
  if (dateFrom) pendingParams.set("date_from", dateFrom);
  if (dateTo) pendingParams.set("date_to", dateTo);

  const {
    data: pendingData,
    isLoading: pendingLoading,
    isError: pendingIsError,
    error: pendingError,
  } = useQuery({
    placeholderData: keepPreviousData,
    queryKey: [
      "pending-bills",
      pendingSearch,
      billingStatusFilter,
      paymentStatusFilter,
      categoryFilter,
      dateFrom,
      dateTo,
    ],
    queryFn: () =>
      apiFetch<{ count: number; results: Booking[] }>(
        `/bookings/pending-bills/?${pendingParams.toString()}`
      ),
    enabled: tab === "pending",
  });

  const { data: categories } = useQuery({
    queryKey: ["categories-filter"],
    queryFn: () => apiFetch<PaginatedResponse<ServiceCategoryRecord>>("/service-categories/"),
  });

  const handleDuplicate = async (id: number) => {
    setActionError("");
    try {
      const dup = await apiFetch<Invoice>(`/invoices/${id}/duplicate/`, { method: "POST" });
      queryClient.invalidateQueries({ queryKey: ["invoices"] });
      navigate(`/invoices/${dup.id}`);
    } catch (err) {
      setActionError((err as Error).message);
    }
  };

  const pendingColumns: DataTableColumn<Booking>[] = [
    {
      key: "booking_id",
      header: "Booking ID",
      render: (b) => (
        <Link
          to={`/bookings/${b.id}`}
          className="font-semibold text-[var(--accent-primary)] hover:underline"
        >
          {b.booking_reference}
        </Link>
      ),
    },
    {
      key: "customer",
      header: "Customer",
      render: (b) => (
        <div>
          <div className="font-medium text-[var(--text-primary)]">{b.customer_name}</div>
          <div className="text-xs text-[var(--text-secondary)]">{b.customer_mobile}</div>
        </div>
      ),
    },
    {
      key: "service",
      header: "Service",
      render: (b) => (
        <div className="text-xs text-[var(--text-secondary)] max-w-[200px] truncate">
          {b.items.map((it) => it.description).join(", ") || b.booking_kind.replace(/_/g, " ")}
        </div>
      ),
    },
    {
      key: "booking_date",
      header: "Booking Date",
      render: (b) => (
        <span className="text-xs text-[var(--text-secondary)]">{b.booking_date}</span>
      ),
    },
    {
      key: "total",
      header: "Total Amount",
      align: "right",
      render: (b) => (
        <span className="font-semibold text-[var(--text-primary)]">₹{b.agreed_value}</span>
      ),
    },
    {
      key: "advance",
      header: "Advance",
      align: "right",
      render: (b) => (
        <span className="text-[var(--accent-success)] font-medium">₹{b.total_collected}</span>
      ),
    },
    {
      key: "balance",
      header: "Balance",
      align: "right",
      render: (b) => (
        <span className="font-semibold text-[var(--accent-primary)]">
          ₹{b.outstanding_amount}
        </span>
      ),
    },
    {
      key: "billing_status",
      header: "Billing Status",
      render: (b) => (
        <div className="flex flex-col gap-1">
          <StatusBadge status={b.billing_status || "NOT_BILLED"} />
          {b.payment_status && (
            <span className="text-[10px] text-[var(--text-secondary)]">
              Pay: {b.payment_status.replace(/_/g, " ")}
            </span>
          )}
        </div>
      ),
    },
    {
      key: "action",
      header: "Action",
      align: "right",
      render: (b) => {
        const activeInv = b.linked_invoices?.find((inv) => inv.status !== "CANCELLED");
        if (!activeInv || b.billing_status === "NOT_BILLED") {
          return (
            <PrimaryButton
              size="sm"
              onClick={() => navigate(`/invoices/new?booking=${b.id}`)}
            >
              <FilePlus2 className="h-3.5 w-3.5" /> Generate Invoice
            </PrimaryButton>
          );
        }
        return (
          <div className="inline-flex items-center justify-end gap-2">
            <Link to={`/invoices/${activeInv.id}`}>
              <SecondaryButton size="sm">View Invoice</SecondaryButton>
            </Link>
            {b.billing_status === "PARTIALLY_BILLED" && (
              <PrimaryButton
                size="sm"
                onClick={() => navigate(`/invoices/new?booking=${b.id}&partial=1`)}
              >
                + Bill
              </PrimaryButton>
            )}
          </div>
        );
      },
    },
  ];

  const invoiceColumns: DataTableColumn<Invoice>[] = [
    {
      key: "invoice_number",
      header: "Invoice No",
      render: (inv) => (
        <Link
          to={`/invoices/${inv.id}`}
          className="font-semibold text-[var(--accent-primary)] hover:underline whitespace-nowrap"
        >
          {inv.invoice_number || inv.draft_reference}
        </Link>
      ),
    },
    {
      key: "booking_ref",
      header: "Booking Ref",
      render: (inv) =>
        inv.booking && inv.booking_reference ? (
          <Link
            to={`/bookings/${inv.booking}`}
            className="text-xs font-medium text-[var(--text-primary)] hover:text-[var(--accent-primary)] hover:underline whitespace-nowrap"
          >
            {inv.booking_reference}
          </Link>
        ) : (
          <span className="text-xs text-[var(--text-secondary)]">Direct</span>
        ),
    },
    {
      key: "customer",
      header: "Customer",
      render: (inv) => (
        <div>
          <div className="font-medium text-[var(--text-primary)]">{inv.customer_name}</div>
          <div className="text-xs text-[var(--text-secondary)]">{inv.customer_mobile}</div>
        </div>
      ),
    },
    {
      key: "date",
      header: "Date",
      render: (inv) => (
        <span className="text-xs text-[var(--text-secondary)] whitespace-nowrap">
          {inv.invoice_date}
        </span>
      ),
    },
    {
      key: "taxable",
      header: "Taxable",
      align: "right",
      render: (inv) => (
        <span className="text-xs text-[var(--text-secondary)]">₹{inv.taxable_amount}</span>
      ),
    },
    {
      key: "gst",
      header: "GST",
      align: "right",
      render: (inv) => {
        const gstTotal = (
          Number(inv.cgst_amount || 0) +
          Number(inv.sgst_amount || 0) +
          Number(inv.igst_amount || 0)
        ).toFixed(2);
        return <span className="text-xs text-[var(--text-secondary)]">₹{gstTotal}</span>;
      },
    },
    {
      key: "grand_total",
      header: "Total",
      align: "right",
      render: (inv) => (
        <span className="font-semibold text-[var(--text-primary)]">₹{inv.grand_total}</span>
      ),
    },
    {
      key: "paid",
      header: "Paid",
      align: "right",
      render: (inv) => {
        const settled = (
          Number(inv.advance_received || 0) + Number(inv.paid_amount || 0)
        ).toFixed(2);
        return <span className="text-xs font-medium text-[var(--accent-success)]">₹{settled}</span>;
      },
    },
    {
      key: "balance_due",
      header: "Outstanding",
      align: "right",
      render: (inv) => (
        <span
          className={`font-semibold ${
            Number(inv.balance_due) > 0
              ? "text-[var(--accent-primary)]"
              : "text-[var(--accent-success)]"
          }`}
        >
          ₹{inv.balance_due}
        </span>
      ),
    },
    {
      key: "status",
      header: "Status",
      render: (inv) => <StatusBadge status={inv.status} />,
    },
    {
      key: "actions",
      header: "Actions",
      align: "right",
      render: (inv) => (
        <div className="inline-flex items-center justify-end gap-2.5 whitespace-nowrap">
          <button
            type="button"
            onClick={() => handleDuplicate(inv.id)}
            title="Duplicate as Draft"
            className="inline-flex items-center gap-1 text-xs font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
          >
            <Copy className="h-3.5 w-3.5" /> Duplicate
          </button>
          <button
            type="button"
            onClick={async () => {
              setActionError("");
              try {
                await downloadAuthenticatedFile(
                  `/invoices/${inv.id}/pdf/`,
                  `${(inv.invoice_number || inv.draft_reference).replace(/\//g, "_")}.pdf`
                );
              } catch (err) {
                setActionError((err as Error).message);
              }
            }}
            className="inline-flex items-center gap-1 text-xs font-semibold text-[var(--accent-primary)] hover:underline"
          >
            <FileDown className="h-3.5 w-3.5" /> PDF
          </button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Billing & GST Invoices"
        subtitle="Bill customer bookings directly, issue tax invoices, track payments, and download A4 PDFs."
        actions={
          <Link to="/invoices/new">
            <PrimaryButton>
              <Plus className="h-4 w-4" /> New Tax Invoice
            </PrimaryButton>
          </Link>
        }
      />

      {actionError && (
        <div role="alert" className="ds-card border-red-200 bg-red-50/70 p-4 text-sm text-red-700">
          {actionError}
        </div>
      )}

      {/* Quick-Filter Tabs */}
      <div className="inline-flex flex-wrap rounded-[var(--radius-pill)] border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-1 gap-1">
        <button
          type="button"
          onClick={() => { setPendingPage(1); setTab("pending"); }}
          className={`px-4 py-2 text-xs sm:text-sm font-semibold rounded-[var(--radius-pill)] transition ${
            tab === "pending"
              ? "bg-[var(--accent-primary)] text-white"
              : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
          }`}
        >
          Pending Bills
        </button>
        <button
          type="button"
          onClick={() => {
            setPage(1);
            setTab("invoices");
            setStatusFilter("");
          }}
          className={`px-4 py-2 text-xs sm:text-sm font-semibold rounded-[var(--radius-pill)] transition ${
            tab === "invoices" && statusFilter === ""
              ? "bg-[var(--accent-primary)] text-white"
              : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
          }`}
        >
          Generated Invoices
        </button>
        <button
          type="button"
          onClick={() => {
            setPage(1);
            setTab("invoices");
            setStatusFilter("PARTIALLY_PAID");
          }}
          className={`px-4 py-2 text-xs sm:text-sm font-semibold rounded-[var(--radius-pill)] transition ${
            tab === "invoices" && statusFilter === "PARTIALLY_PAID"
              ? "bg-[var(--accent-primary)] text-white"
              : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
          }`}
        >
          Partially Paid
        </button>
        <button
          type="button"
          onClick={() => {
            setPage(1);
            setTab("invoices");
            setStatusFilter("PAID");
          }}
          className={`px-4 py-2 text-xs sm:text-sm font-semibold rounded-[var(--radius-pill)] transition ${
            tab === "invoices" && statusFilter === "PAID"
              ? "bg-[var(--accent-primary)] text-white"
              : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
          }`}
        >
          Fully Paid
        </button>
        <button
          type="button"
          onClick={() => {
            setPage(1);
            setTab("outstanding");
            setStatusFilter("");
          }}
          className={`px-4 py-2 text-xs sm:text-sm font-semibold rounded-[var(--radius-pill)] transition ${
            tab === "outstanding"
              ? "bg-[var(--accent-primary)] text-white"
              : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
          }`}
        >
          Outstanding Payments
        </button>
      </div>

      {tab === "pending" && (
        <>
          {pendingIsError && (
            <div className="ds-card border-red-200 bg-red-50/70 p-4 text-sm text-red-700">
              {(pendingError as Error).message}
            </div>
          )}
          {pendingLoading && <LoadingSkeleton rows={6} />}
          {pendingData && (
            <DataTable
              columns={pendingColumns}
              data={pendingData.results.slice((pendingPage - 1) * 25, pendingPage * 25)}
              footer={<ListPagination page={pendingPage} count={pendingData.count} hasNext={pendingPage * 25 < pendingData.count} onPage={setPendingPage} />}
              rowKey={(b) => b.id}
              toolbar={
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3">
                  <div className="relative lg:col-span-2">
                    <Search className="h-4 w-4 text-[var(--text-secondary)] absolute left-3.5 top-1/2 -translate-y-1/2" />
                    <input
                      type="text"
                      value={pendingSearch}
                      onChange={(e) => { setPendingSearch(e.target.value); setPendingPage(1); }}
                      placeholder="Search booking ID, customer..."
                      className="ds-input pl-10"
                    />
                  </div>
                  <select
                    value={billingStatusFilter}
                    onChange={(e) => { setBillingStatusFilter(e.target.value); setPendingPage(1); }}
                    className="ds-input"
                  >
                    <option value="">All Billing Status</option>
                    <option value="NOT_BILLED">Pending Billing</option>
                    <option value="PARTIALLY_BILLED">Partially Billed</option>
                    <option value="FULLY_BILLED">Fully Billed</option>
                  </select>
                  <select
                    value={paymentStatusFilter}
                    onChange={(e) => { setPaymentStatusFilter(e.target.value); setPendingPage(1); }}
                    className="ds-input"
                  >
                    <option value="">All Payment Status</option>
                    <option value="UNPAID">Unpaid</option>
                    <option value="PARTIALLY_PAID">Partially Paid</option>
                    <option value="PAID">Fully Paid</option>
                  </select>
                  <select
                    value={categoryFilter}
                    onChange={(e) => { setCategoryFilter(e.target.value); setPendingPage(1); }}
                    className="ds-input"
                  >
                    <option value="">All Categories</option>
                    {categories?.results.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                  <div className="flex gap-2">
                    <input
                      type="date"
                      value={dateFrom}
                      onChange={(e) => { setDateFrom(e.target.value); setPendingPage(1); }}
                      aria-label="From date"
                      className="ds-input px-2 text-xs"
                    />
                    <input
                      type="date"
                      value={dateTo}
                      onChange={(e) => { setDateTo(e.target.value); setPendingPage(1); }}
                      aria-label="To date"
                      className="ds-input px-2 text-xs"
                    />
                  </div>
                </div>
              }
              emptyState={
                <EmptyState
                  title="No bookings pending billing"
                  description="New customer bookings will automatically appear here ready for invoicing."
                  action={
                    <Link to="/bookings/new">
                      <PrimaryButton size="sm">
                        <Plus className="h-3.5 w-3.5" /> New Booking
                      </PrimaryButton>
                    </Link>
                  }
                />
              }
            />
          )}
        </>
      )}

      {(tab === "invoices" || tab === "outstanding") && (
        <>
          {isError && (
            <div className="ds-card border-red-200 bg-red-50/70 p-4 text-sm text-red-700">
              {(error as Error).message}
            </div>
          )}

          {isLoading && <LoadingSkeleton rows={6} />}

          {data && (
            <DataTable
              columns={invoiceColumns}
              data={data.results}
              footer={<ListPagination page={page} count={data.count} hasNext={Boolean(data.next)} onPage={setPage} />}
              rowKey={(inv) => inv.id}
              toolbar={
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  <div className="relative md:col-span-2">
                    <Search className="h-4 w-4 text-[var(--text-secondary)] absolute left-3.5 top-1/2 -translate-y-1/2" />
                    <input
                      type="text"
                      value={search}
                      onChange={(e) => { setSearch(e.target.value); setPage(1); }}
                      placeholder="Search invoice #, draft ref, customer name or mobile..."
                      className="ds-input pl-10"
                    />
                  </div>
                  <select
                    value={statusFilter}
                    onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}
                    className="ds-input"
                  >
                    <option value="">All Statuses</option>
                    <option value="DRAFT">Draft</option>
                    <option value="ISSUED">Issued</option>
                    <option value="PARTIALLY_PAID">Partially Paid</option>
                    <option value="PAID">Paid</option>
                    <option value="CANCELLED">Cancelled</option>
                  </select>
                </div>
              }
              emptyState={
                <EmptyState
                  title="No invoices found"
                  description="Try adjusting your search or create a new GST tax invoice."
                  action={
                    <Link to="/invoices/new">
                      <PrimaryButton size="sm">
                        <Plus className="h-3.5 w-3.5" /> New Tax Invoice
                      </PrimaryButton>
                    </Link>
                  }
                />
              }
            />
          )}
        </>
      )}
    </div>
  );
}

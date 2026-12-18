import { useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { FileDown } from "lucide-react";
import { apiFetch, downloadAuthenticatedFile, type PaginatedResponse, type PaymentRecord } from "../lib/api";
import { DataTable, ListSearch, ListPagination, EmptyState, LoadingSkeleton, PageHeader, type DataTableColumn } from "../components/ui";
import { StatusBadge } from "../components/StatusBadge";

export function PaymentsPage() {
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const { data, isLoading, isError, error } = useQuery({
    placeholderData: keepPreviousData,
    queryKey: ["payments", search, page],
    queryFn: () => apiFetch<PaginatedResponse<PaymentRecord>>(`/payments/?search=${encodeURIComponent(search)}&page=${page}`),
  });

  const columns: DataTableColumn<PaymentRecord>[] = [
    {
      key: "reference",
      header: "Reference",
      render: (p) => (
        <span className="font-semibold text-[var(--accent-primary)]">{p.payment_reference}</span>
      ),
    },
    {
      key: "customer",
      header: "Customer",
      render: (p) => (
        <span className="font-medium text-[var(--text-primary)]">{p.customer_name}</span>
      ),
    },
    {
      key: "type",
      header: "Type",
      render: (p) => <StatusBadge status={p.payment_type} />,
    },
    {
      key: "method",
      header: "Method",
      render: (p) => (
        <span className="text-xs text-[var(--text-secondary)]">
          {p.payment_method.replace(/_/g, " ")}
        </span>
      ),
    },
    {
      key: "amount",
      header: "Amount (₹)",
      align: "right",
      render: (p) => (
        <span className="font-semibold text-[var(--accent-success)]">₹{p.amount}</span>
      ),
    },
    {
      key: "receipt",
      header: "Receipt",
      align: "right",
      render: (p) => (
        <button
          type="button"
          onClick={() =>
            downloadAuthenticatedFile(
              `/payments/${p.id}/receipt-pdf/`,
              `${p.payment_reference}.pdf`
            )
          }
          className="inline-flex items-center gap-1 text-xs font-semibold text-[var(--accent-primary)] hover:underline"
        >
          <FileDown className="h-3.5 w-3.5" /> Receipt
        </button>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Payments & Receipts"
        subtitle="Customer collections, advances, refunds, and PDF receipts."
      />

      {isError && (
        <div className="ds-card border-red-200 bg-red-50/70 p-4 text-sm text-red-700">
          {(error as Error).message}
        </div>
      )}

      {isLoading && <LoadingSkeleton rows={5} />}

      {data && (
        <DataTable
          columns={columns}
          data={data.results}
          toolbar={<ListSearch value={search} onChange={v => { setSearch(v); setPage(1); }} placeholder="Search payments…" />}
          footer={<ListPagination page={page} count={data.count} hasNext={Boolean(data.next)} onPage={setPage} />}
          rowKey={(p) => p.id}
          emptyState={
            <EmptyState
              title="No payments recorded yet"
              description="Customer payments and advance receipts will appear here."
            />
          }
        />
      )}
    </div>
  );
}

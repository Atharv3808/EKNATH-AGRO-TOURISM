import { useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { apiFetch, type PaginatedResponse, type VendorRecord } from "../lib/api";
import { DataTable, ListSearch, ListPagination, EmptyState, LoadingSkeleton, PageHeader, type DataTableColumn } from "../components/ui";

export function VendorsPage() {
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const { data, isLoading, isError, error } = useQuery({
    placeholderData: keepPreviousData,
    queryKey: ["vendors", search, page],
    queryFn: () => apiFetch<PaginatedResponse<VendorRecord>>(`/vendors/?search=${encodeURIComponent(search)}&page=${page}`),
  });

  const columns: DataTableColumn<VendorRecord>[] = [
    {
      key: "name",
      header: "Vendor",
      render: (v) => <span className="font-semibold text-[var(--text-primary)]">{v.name}</span>,
    },
    {
      key: "contact",
      header: "Contact",
      render: (v) => (
        <span className="text-[var(--text-secondary)]">{v.contact_person || "-"}</span>
      ),
    },
    {
      key: "mobile",
      header: "Mobile",
      render: (v) => <span className="text-[var(--text-primary)]">{v.mobile}</span>,
    },
    {
      key: "category",
      header: "Category",
      render: (v) => (
        <span className="text-xs text-[var(--text-secondary)]">{v.category || "-"}</span>
      ),
    },
    {
      key: "gstin",
      header: "GSTIN",
      render: (v) => (
        <span className="font-mono text-xs text-[var(--text-secondary)]">{v.gstin || "-"}</span>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Vendors"
        subtitle="Supplier directory, GSTINs, and vendor ledgers."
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
          toolbar={<ListSearch value={search} onChange={v => { setSearch(v); setPage(1); }} placeholder="Search vendors…" />}
          footer={<ListPagination page={page} count={data.count} hasNext={Boolean(data.next)} onPage={setPage} />}
          rowKey={(v) => v.id}
          emptyState={
            <EmptyState
              title="No vendors found"
              description="Registered suppliers and vendor GSTINs will appear here."
            />
          }
        />
      )}
    </div>
  );
}

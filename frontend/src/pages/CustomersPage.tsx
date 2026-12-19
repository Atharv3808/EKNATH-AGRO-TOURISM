import { useState } from "react";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Building2, Pencil, Plus, Search, UserCheck, Users } from "lucide-react";
import {
  apiFetch,
  type Booking,
  type Customer,
  type Invoice,
  type PaginatedResponse,
  type PaymentRecord,
} from "../lib/api";
import {
  DashboardCard,
  DataTable,
  ListPagination,
  EmptyState,
  LoadingSkeleton,
  Modal,
  PageHeader,
  PrimaryButton,
  SecondaryButton,
  useToast,
  type DataTableColumn,
} from "../components/ui";
import { StatusBadge } from "../components/StatusBadge";
import { QuickAddCustomerModal } from "../components/QuickAddCustomerModal";

export function CustomersPage() {
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [showForm, setShowForm] = useState(false);
  const [editingCustomer, setEditingCustomer] = useState<Customer | null>(null);
  const [selectedCustomer, setSelectedCustomer] = useState<Customer | null>(null);

  const { data, isLoading, isError, error: fetchError } = useQuery({
    placeholderData: keepPreviousData,
    queryKey: ["customers", search, page],
    queryFn: () =>
      apiFetch<PaginatedResponse<Customer>>(
        `/customers/?search=${encodeURIComponent(search)}&page=${page}`
      ),
  });

  const { data: custBookings } = useQuery({
    queryKey: ["customer-bookings", selectedCustomer?.id],
    queryFn: () =>
      apiFetch<PaginatedResponse<Booking>>(`/bookings/?customer=${selectedCustomer!.id}`),
    enabled: Boolean(selectedCustomer),
  });

  const { data: custInvoices } = useQuery({
    queryKey: ["customer-invoices", selectedCustomer?.id],
    queryFn: () =>
      apiFetch<PaginatedResponse<Invoice>>(`/invoices/?customer=${selectedCustomer!.id}`),
    enabled: Boolean(selectedCustomer),
  });

  const { data: custPayments } = useQuery({
    queryKey: ["customer-payments", selectedCustomer?.id],
    queryFn: () =>
      apiFetch<PaginatedResponse<PaymentRecord>>(
        `/payments/?customer=${selectedCustomer!.id}`
      ),
    enabled: Boolean(selectedCustomer),
  });

  const handleToggleActive = async (c: Customer) => {
    try {
      const nextActive = c.is_active === false ? true : false;
      await apiFetch<Customer>(`/customers/${c.id}/`, {
        method: "PATCH",
        body: JSON.stringify({ is_active: nextActive }),
      });
      toast.success(nextActive ? "Customer reactivated." : "Customer deactivated (historical invoices preserved).");
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["customers"] }),
        queryClient.invalidateQueries({ queryKey: ["customers-list"] }),
        queryClient.invalidateQueries({ queryKey: ["customers-billing"] }),
        queryClient.invalidateQueries({ queryKey: ["quick-bill-customers"] }),
      ]);
      if (selectedCustomer?.id === c.id) {
        setSelectedCustomer({ ...c, is_active: nextActive });
      }
    } catch (err) {
      toast.error((err as Error).message);
    }
  };

  const totalCustomers = data?.count ?? 0;
  const businessCount =
    data?.results.filter((c) => c.customer_type === "BUSINESS").length ?? 0;
  const individualCount =
    data?.results.filter((c) => c.customer_type === "INDIVIDUAL").length ?? 0;

  const totalOutstanding =
    custInvoices?.results
      .filter((inv) => inv.status !== "CANCELLED")
      .reduce((acc, inv) => acc + Number(inv.balance_due || 0), 0) ?? 0;

  const columns: DataTableColumn<Customer>[] = [
    {
      key: "name",
      header: "Name",
      render: (c) => <span className="font-semibold text-[var(--text-primary)]">{c.name}</span>,
    },
    {
      key: "mobile",
      header: "Mobile",
      render: (c) => (
        <div className="text-[var(--text-primary)]">
          <span>{c.mobile}</span>
          {c.alternate_mobile && (
            <span className="block text-[11px] text-[var(--text-secondary)]">Alt: {c.alternate_mobile}</span>
          )}
        </div>
      ),
    },
    {
      key: "city",
      header: "City",
      render: (c) => <span className="text-[var(--text-secondary)]">{c.city || "-"}</span>,
    },
    {
      key: "type",
      header: "Type",
      render: (c) => <StatusBadge status={c.customer_type} />,
    },
    {
      key: "status",
      header: "Status",
      render: (c) => <StatusBadge status={c.is_active === false ? "INACTIVE" : "ACTIVE"} />,
    },
    {
      key: "action",
      header: "Actions",
      align: "right",
      render: (c) => (
        <div className="inline-flex items-center gap-3">
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              setEditingCustomer(c);
            }}
            className="inline-flex items-center gap-1 text-xs font-semibold text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
          >
            <Pencil className="h-3 w-3" /> Edit
          </button>
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              void handleToggleActive(c);
            }}
            className={`text-xs font-semibold ${
              c.is_active === false ? "text-[var(--accent-success)]" : "text-red-600"
            } hover:underline`}
          >
            {c.is_active === false ? "Activate" : "Deactivate"}
          </button>
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              setSelectedCustomer(c);
            }}
            className="text-xs font-semibold text-[var(--accent-primary)] hover:underline"
          >
            View History
          </button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Customers"
        subtitle="Manage guest and corporate profiles, booking history, and outstanding balances."
        actions={
          <PrimaryButton onClick={() => setShowForm(true)}>
            <Plus className="h-4 w-4" /> Add Customer
          </PrimaryButton>
        }
      />

      {data && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <DashboardCard
            label="Total Customers"
            value={totalCustomers}
            icon={<Users className="h-4 w-4" />}
            accent="primary"
          />
          <DashboardCard
            label="Individual Guests"
            value={individualCount}
            icon={<UserCheck className="h-4 w-4" />}
          />
          <DashboardCard
            label="Corporate / Business"
            value={businessCount}
            icon={<Building2 className="h-4 w-4" />}
          />
        </div>
      )}

      <QuickAddCustomerModal
        open={showForm || Boolean(editingCustomer)}
        initialCustomer={editingCustomer}
        onClose={() => {
          setShowForm(false);
          setEditingCustomer(null);
        }}
        onCreated={(saved) => {
          if (selectedCustomer?.id === saved.id) setSelectedCustomer(saved);
        }}
      />

      {/* Customer Profile & History Modal */}
      <Modal
        open={Boolean(selectedCustomer)}
        onClose={() => setSelectedCustomer(null)}
        title={selectedCustomer ? selectedCustomer.name : "Customer Profile"}
        subtitle={
          selectedCustomer
            ? `${selectedCustomer.mobile}${selectedCustomer.alternate_mobile ? ` / ${selectedCustomer.alternate_mobile}` : ""} • ${selectedCustomer.city || selectedCustomer.state}`
            : undefined
        }
        maxWidth="xl"
      >
        {selectedCustomer && (
          <div className="space-y-5 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-canvas)]/50 px-3 py-2">
              <div className="space-y-0.5">
                {selectedCustomer.address && <p><strong>Address:</strong> {selectedCustomer.address}</p>}
                {selectedCustomer.email && <p><strong>Email:</strong> {selectedCustomer.email}</p>}
                {selectedCustomer.gstin && <p><strong>GSTIN:</strong> <span className="font-mono">{selectedCustomer.gstin}</span></p>}
                {!selectedCustomer.address && !selectedCustomer.email && !selectedCustomer.gstin && (
                  <p className="text-[var(--text-secondary)]">No extra contact details saved.</p>
                )}
              </div>
              <SecondaryButton size="sm" onClick={() => setEditingCustomer(selectedCustomer)}>
                <Pencil className="h-3.5 w-3.5" /> Edit Customer
              </SecondaryButton>
            </div>
            <div className="grid grid-cols-3 gap-3">
              <div className="rounded-xl bg-[var(--bg-canvas)] p-3 border border-[var(--border-subtle)]">
                <span className="text-[var(--text-secondary)]">Bookings</span>
                <p className="text-base font-bold text-[var(--text-primary)] mt-0.5">
                  {custBookings?.count ?? 0}
                </p>
              </div>
              <div className="rounded-xl bg-[var(--bg-canvas)] p-3 border border-[var(--border-subtle)]">
                <span className="text-[var(--text-secondary)]">Invoices</span>
                <p className="text-base font-bold text-[var(--text-primary)] mt-0.5">
                  {custInvoices?.count ?? 0}
                </p>
              </div>
              <div className="rounded-xl bg-[var(--bg-canvas)] p-3 border border-[var(--border-subtle)]">
                <span className="text-[var(--text-secondary)]">Outstanding Balance</span>
                <p className="text-base font-bold text-[var(--accent-primary)] mt-0.5">
                  ₹{totalOutstanding.toFixed(2)}
                </p>
              </div>
            </div>

            <div className="space-y-2">
              <h4 className="font-semibold text-[var(--text-primary)]">Booking History</h4>
              {!custBookings || custBookings.results.length === 0 ? (
                <p className="text-[var(--text-secondary)]">No bookings recorded.</p>
              ) : (
                <div className="divide-y divide-[var(--border-subtle)] border border-[var(--border-subtle)] rounded-xl">
                  {custBookings.results.slice(0, 5).map((b) => (
                    <div key={b.id} className="p-2.5 flex items-center justify-between">
                      <Link
                        to={`/bookings/${b.id}`}
                        className="font-semibold text-[var(--accent-primary)] hover:underline"
                      >
                        {b.booking_reference}
                      </Link>
                      <span>₹{b.agreed_value}</span>
                      <StatusBadge status={b.status} />
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="space-y-2">
              <h4 className="font-semibold text-[var(--text-primary)]">Invoice History</h4>
              {!custInvoices || custInvoices.results.length === 0 ? (
                <p className="text-[var(--text-secondary)]">No invoices recorded.</p>
              ) : (
                <div className="divide-y divide-[var(--border-subtle)] border border-[var(--border-subtle)] rounded-xl">
                  {custInvoices.results.slice(0, 5).map((inv) => (
                    <div key={inv.id} className="p-2.5 flex items-center justify-between">
                      <Link
                        to={`/invoices/${inv.id}`}
                        className="font-semibold text-[var(--accent-primary)] hover:underline"
                      >
                        {inv.invoice_number || inv.draft_reference}
                      </Link>
                      <span>₹{inv.grand_total} (Due: ₹{inv.balance_due})</span>
                      <StatusBadge status={inv.status} />
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="space-y-2">
              <h4 className="font-semibold text-[var(--text-primary)]">Payment History</h4>
              {!custPayments || custPayments.results.length === 0 ? (
                <p className="text-[var(--text-secondary)]">No payments recorded.</p>
              ) : (
                <div className="divide-y divide-[var(--border-subtle)] border border-[var(--border-subtle)] rounded-xl">
                  {custPayments.results.slice(0, 5).map((p) => (
                    <div key={p.id} className="p-2.5 flex items-center justify-between">
                      <span className="font-semibold">{p.payment_reference}</span>
                      <span>{p.payment_method}</span>
                      <span className="font-semibold text-[var(--accent-success)]">
                        ₹{p.amount}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </Modal>

      {isError && (
        <div className="ds-card border-red-200 bg-red-50/70 p-4 text-sm text-red-700">
          {(fetchError as Error).message}
        </div>
      )}

      {isLoading && <LoadingSkeleton rows={5} />}

      {data && (
        <DataTable
          columns={columns}
          data={data.results}
          footer={<ListPagination page={page} count={data.count} hasNext={Boolean(data.next)} onPage={setPage} />}
          rowKey={(c) => c.id}
          onRowClick={(c) => setSelectedCustomer(c)}
          toolbar={
            <div className="relative max-w-md">
              <Search className="h-4 w-4 text-[var(--text-secondary)] absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={search}
                onChange={(e) => { setSearch(e.target.value); setPage(1); }}
                placeholder="Search by name, mobile, GSTIN..."
                className="ds-input pl-10"
              />
            </div>
          }
          emptyState={
            <EmptyState
              title="No customers found"
              description="Add your first customer or adjust your search query."
            />
          }
        />
      )}
    </div>
  );
}

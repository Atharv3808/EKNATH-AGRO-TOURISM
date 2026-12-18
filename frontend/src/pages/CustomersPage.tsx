import { useState, type FormEvent } from "react";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Building2, Plus, Search, UserCheck, Users } from "lucide-react";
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

export function CustomersPage() {
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [showForm, setShowForm] = useState(false);
  const [selectedCustomer, setSelectedCustomer] = useState<Customer | null>(null);
  const [name, setName] = useState("");
  const [mobile, setMobile] = useState("");
  const [city, setCity] = useState("");
  const [gstin, setGstin] = useState("");
  const [customerType, setCustomerType] = useState<"INDIVIDUAL" | "BUSINESS">("INDIVIDUAL");
  const [error, setError] = useState("");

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

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await apiFetch("/customers/", {
        method: "POST",
        body: JSON.stringify({
          name,
          mobile,
          city,
          gstin,
          customer_type: customerType,
          state: "Maharashtra",
          state_code: "27",
        }),
      });
      setName("");
      setMobile("");
      setCity("");
      setGstin("");
      setShowForm(false);
      toast.success("Customer profile created.");
      queryClient.invalidateQueries({ queryKey: ["customers"] });
    } catch (err) {
      setError((err as Error).message);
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
      render: (c) => <span className="text-[var(--text-primary)]">{c.mobile}</span>,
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
      key: "action",
      header: "Profile",
      align: "right",
      render: (c) => (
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

      <Modal
        open={showForm}
        onClose={() => setShowForm(false)}
        title="Add Customer"
        subtitle="Create a new individual guest or corporate billing profile."
        maxWidth="lg"
      >
        <form onSubmit={handleCreate} className="space-y-4">
          {error && (
            <div className="rounded-xl bg-red-50 border border-red-200 p-3 text-xs text-red-700">
              {error}
            </div>
          )}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input
              required
              placeholder="Name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="ds-input"
            />
            <input
              required
              placeholder="Mobile (10 digits)"
              value={mobile}
              onChange={(e) => setMobile(e.target.value)}
              className="ds-input"
            />
            <input
              placeholder="City"
              value={city}
              onChange={(e) => setCity(e.target.value)}
              className="ds-input"
            />
            <input
              placeholder="GSTIN (optional)"
              value={gstin}
              onChange={(e) => setGstin(e.target.value)}
              className="ds-input"
            />
            <select
              value={customerType}
              onChange={(e) => setCustomerType(e.target.value as "INDIVIDUAL" | "BUSINESS")}
              className="ds-input sm:col-span-2"
            >
              <option value="INDIVIDUAL">Individual</option>
              <option value="BUSINESS">Business</option>
            </select>
          </div>
          <div className="flex justify-end gap-2.5 pt-2">
            <SecondaryButton onClick={() => setShowForm(false)}>Cancel</SecondaryButton>
            <PrimaryButton type="submit">Save Customer</PrimaryButton>
          </div>
        </form>
      </Modal>

      {/* Customer Profile & History Modal */}
      <Modal
        open={Boolean(selectedCustomer)}
        onClose={() => setSelectedCustomer(null)}
        title={selectedCustomer ? selectedCustomer.name : "Customer Profile"}
        subtitle={
          selectedCustomer
            ? `${selectedCustomer.mobile} • ${selectedCustomer.city || selectedCustomer.state}`
            : undefined
        }
        maxWidth="xl"
      >
        {selectedCustomer && (
          <div className="space-y-5 text-xs">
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

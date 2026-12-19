import { useState, type FormEvent } from "react";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileDown, Plus } from "lucide-react";
import {
  apiFetch,
  downloadAuthenticatedFile,
  type Customer,
  type Invoice,
  type PaginatedResponse,
  type PaymentRecord,
} from "../lib/api";
import {
  DataTable,
  ListSearch,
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
import { fetchAllPages } from "../lib/pagination";

export function PaymentsPage() {
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [showModal, setShowModal] = useState(false);
  const [customerId, setCustomerId] = useState("");
  const [invoiceId, setInvoiceId] = useState("");
  const [paymentType, setPaymentType] = useState("PARTIAL");
  const [paymentMethod, setPaymentMethod] = useState("UPI");
  const [amount, setAmount] = useState("");
  const [txId, setTxId] = useState("");
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState("");

  const { data, isLoading, isError, error } = useQuery({
    placeholderData: keepPreviousData,
    queryKey: ["payments", search, page],
    queryFn: () => apiFetch<PaginatedResponse<PaymentRecord>>(`/payments/?search=${encodeURIComponent(search)}&page=${page}`),
  });

  const { data: customers } = useQuery({
    queryKey: ["customers-payments"],
    queryFn: () => fetchAllPages<Customer>("/customers/"),
    enabled: showModal,
  });

  const { data: outstandingInvoices } = useQuery({
    queryKey: ["outstanding-invoices-payments", customerId],
    queryFn: () =>
      fetchAllPages<Invoice>(
        `/invoices/?outstanding=true${customerId ? `&customer=${customerId}` : ""}`
      ),
    enabled: showModal,
  });

  const handleRecordPayment = async (e: FormEvent) => {
    e.preventDefault();
    if (!customerId || !amount) return;
    setFormError("");
    setSaving(true);
    try {
      const selectedInv = outstandingInvoices?.find((i) => String(i.id) === invoiceId);
      await apiFetch("/payments/", {
        method: "POST",
        body: JSON.stringify({
          customer: Number(customerId),
          booking: selectedInv?.booking || null,
          payment_type: paymentType,
          payment_method: paymentMethod,
          amount,
          transaction_id: txId,
          notes,
          ...(invoiceId
            ? { allocations: [{ invoice: Number(invoiceId), allocated_amount: amount }] }
            : {}),
        }),
      });
      toast.success("Payment recorded successfully.");
      setShowModal(false);
      setCustomerId("");
      setInvoiceId("");
      setAmount("");
      setTxId("");
      setNotes("");
      queryClient.invalidateQueries({ queryKey: ["payments"] });
      queryClient.invalidateQueries({ queryKey: ["invoices"] });
      queryClient.invalidateQueries({ queryKey: ["bookings"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
    } catch (err) {
      setFormError((err as Error).message);
    } finally {
      setSaving(false);
    }
  };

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
        actions={
          <PrimaryButton onClick={() => setShowModal(true)}>
            <Plus className="h-4 w-4" /> Record Payment
          </PrimaryButton>
        }
      />

      <Modal
        open={showModal}
        onClose={() => setShowModal(false)}
        title="Record Customer Payment"
        subtitle="Store a new payment or refund transaction and synchronize invoice/booking balances."
        maxWidth="md"
      >
        <form onSubmit={handleRecordPayment} className="space-y-4">
          {formError && (
            <div role="alert" className="rounded-xl bg-red-50 border border-red-200 p-3 text-xs text-red-700">
              {formError}
            </div>
          )}
          <label className="field-label">
            Customer
            <select
              required
              value={customerId}
              onChange={(e) => {
                setCustomerId(e.target.value);
                setInvoiceId("");
              }}
              className="ds-input"
            >
              <option value="">-- Select Customer --</option>
              {(customers || []).map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} ({c.mobile})
                </option>
              ))}
            </select>
          </label>
          <label className="field-label">
            Link to Outstanding Invoice (Optional)
            <select
              value={invoiceId}
              onChange={(e) => {
                setInvoiceId(e.target.value);
                const inv = outstandingInvoices?.find((i) => String(i.id) === e.target.value);
                if (inv) {
                  setCustomerId(String(inv.customer));
                  setAmount(inv.balance_due);
                }
              }}
              className="ds-input"
            >
              <option value="">-- Unallocated / Advance --</option>
              {(outstandingInvoices || []).map((inv) => (
                <option key={inv.id} value={inv.id}>
                  {inv.invoice_number || inv.draft_reference} · {inv.customer_name} · Due ₹{inv.balance_due}
                </option>
              ))}
            </select>
          </label>
          <div className="grid grid-cols-2 gap-3">
            <label className="field-label">
              Payment Type
              <select
                value={paymentType}
                onChange={(e) => setPaymentType(e.target.value)}
                className="ds-input"
              >
                <option value="ADVANCE">Advance</option>
                <option value="PARTIAL">Partial Payment</option>
                <option value="FINAL">Final Payment</option>
                <option value="REFUND">Refund</option>
              </select>
            </label>
            <label className="field-label">
              Payment Method
              <select
                value={paymentMethod}
                onChange={(e) => setPaymentMethod(e.target.value)}
                className="ds-input"
              >
                <option value="UPI">UPI</option>
                <option value="CASH">Cash</option>
                <option value="BANK_TRANSFER">Bank Transfer</option>
                <option value="CARD">Card</option>
              </select>
            </label>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <label className="field-label">
              Amount (₹)
              <input
                type="number"
                step="0.01"
                min="0.01"
                required
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                className="ds-input"
              />
            </label>
            <label className="field-label">
              Transaction Ref (Optional)
              <input
                type="text"
                value={txId}
                onChange={(e) => setTxId(e.target.value)}
                placeholder="UTR / UPI ref"
                className="ds-input"
              />
            </label>
          </div>
          <label className="field-label">
            Notes (Optional)
            <input
              type="text"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Payment remarks"
              className="ds-input"
            />
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <SecondaryButton onClick={() => setShowModal(false)}>Cancel</SecondaryButton>
            <PrimaryButton type="submit" disabled={saving}>
              {saving ? "Saving..." : "Record Payment"}
            </PrimaryButton>
          </div>
        </form>
      </Modal>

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

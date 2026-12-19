import { useState, type FormEvent } from "react";
import { useParams, Link } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CreditCard, FileDown, FilePlus2, FileText } from "lucide-react";
import { apiFetch, downloadAuthenticatedFile, type Booking, type BookingLedgerResponse } from "../lib/api";
import { StatusBadge } from "../components/StatusBadge";
import { Modal, PrimaryButton, SecondaryButton } from "../components/ui";

export function BookingDetailPage() {
  const { id } = useParams();
  const queryClient = useQueryClient();

  const [actionError, setActionError] = useState("");
  const [checkInGuests, setCheckInGuests] = useState("");
  const [checkInNotes, setCheckInNotes] = useState("");
  const [checkOutNotes, setCheckOutNotes] = useState("");
  const [cancelReason, setCancelReason] = useState("");

  const [payType, setPayType] = useState("PARTIAL_PAYMENT");
  const [payMethod, setPayMethod] = useState("UPI");
  const [payAmount, setPayAmount] = useState("");
  const [payRef, setPayRef] = useState("");

  // Invoice payment modal state
  const [invPayModalOpen, setInvPayModalOpen] = useState(false);
  const [invPayInvoiceId, setInvPayInvoiceId] = useState<number | null>(null);
  const [invPayMethod, setInvPayMethod] = useState("UPI");
  const [invPayType, setInvPayType] = useState("PARTIAL");
  const [invPayAmount, setInvPayAmount] = useState("");
  const [invPayTxId, setInvPayTxId] = useState("");
  const [invPaySaving, setInvPaySaving] = useState(false);

  const { data: booking, isLoading } = useQuery({
    queryKey: ["booking", id],
    queryFn: () => apiFetch<Booking>(`/bookings/${id}/`),
  });

  const { data: ledger } = useQuery({
    queryKey: ["booking-ledger", id],
    queryFn: () => apiFetch<BookingLedgerResponse>(`/bookings/${id}/ledger/`),
  });

  const { data: gstPreview } = useQuery({
    queryKey: ["booking-detail-gst-preview", id],
    queryFn: () => apiFetch<{
      items: {
        booking_item: number;
        sac_code: string;
        gst_rate: string | null;
        taxable_value?: string;
        cgst_amount: string | null;
        sgst_amount: string | null;
        igst_amount: string | null;
        line_total: string | null;
        gst_rule_missing: boolean;
      }[];
      totals: {
        taxable_amount: string;
        cgst_amount: string;
        sgst_amount: string;
        igst_amount: string;
        round_off_amount?: string;
        grand_total: string;
      };
    }>(`/invoices/booking-preview/?booking_id=${id}`),
    enabled: Boolean(id && booking && !["CANCELLED", "NO_SHOW"].includes(booking.status)),
    retry: false,
  });

  const refreshAll = () => {
    queryClient.invalidateQueries({ queryKey: ["booking", id] });
    queryClient.invalidateQueries({ queryKey: ["booking-ledger", id] });
    queryClient.invalidateQueries({ queryKey: ["booking-detail-gst-preview", id] });
    queryClient.invalidateQueries({ queryKey: ["bookings"] });
    queryClient.invalidateQueries({ queryKey: ["booking-dashboard"] });
    queryClient.invalidateQueries({ queryKey: ["invoices"] });
    queryClient.invalidateQueries({ queryKey: ["payments"] });
    queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
  };

  const runAction = async (endpoint: string, body?: object) => {
    setActionError("");
    try {
      await apiFetch(`/bookings/${id}/${endpoint}/`, {
        method: "POST",
        body: body ? JSON.stringify(body) : undefined,
      });
      refreshAll();
    } catch (err) {
      setActionError((err as Error).message);
    }
  };

  const handlePayment = async (e: FormEvent) => {
    e.preventDefault();
    setActionError("");
    try {
      await apiFetch(`/bookings/${id}/payments/`, {
        method: "POST",
        body: JSON.stringify({
          entry_type: payType,
          payment_method: payMethod,
          amount: payAmount,
          transaction_reference: payRef,
        }),
      });
      setPayAmount("");
      setPayRef("");
      refreshAll();
    } catch (err) {
      setActionError((err as Error).message);
    }
  };

  const handleInvoicePayment = async (e: FormEvent) => {
    e.preventDefault();
    if (!booking || !invPayInvoiceId) return;
    setActionError("");
    setInvPaySaving(true);
    try {
      await apiFetch("/payments/", {
        method: "POST",
        body: JSON.stringify({
          customer: booking.customer,
          booking: booking.id,
          payment_type: invPayType,
          payment_method: invPayMethod,
          amount: invPayAmount,
          transaction_id: invPayTxId,
          allocations: [{ invoice: invPayInvoiceId, allocated_amount: invPayAmount }],
        }),
      });
      setInvPayModalOpen(false);
      setInvPayAmount("");
      setInvPayTxId("");
      refreshAll();
    } catch (err) {
      setActionError((err as Error).message);
    } finally {
      setInvPaySaving(false);
    }
  };

  if (isLoading || !booking) {
    return <p className="text-sm text-[var(--text-secondary)]">Loading booking details...</p>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-bold tracking-tight text-[var(--text-primary)]">{booking.booking_reference}</h1>
            <StatusBadge status={booking.status} />
          </div>
          <p className="text-sm text-[var(--text-secondary)] mt-1">
            {booking.customer_name} ({booking.customer_mobile}) &bull; {booking.booking_kind}
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          {["ENQUIRY", "TENTATIVE"].includes(booking.status) && (
            <button
              type="button"
              onClick={() => runAction("confirm")}
              className="h-10 rounded-[var(--radius-pill)] bg-[var(--accent-primary)] px-5 text-sm font-semibold text-white hover:brightness-95 transition"
            >
              Confirm Booking
            </button>
          )}
          <Link
            to="/bookings"
            className="inline-flex items-center h-10 rounded-[var(--radius-pill)] border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-5 text-sm font-medium text-[var(--text-primary)] hover:bg-[var(--bg-canvas)] transition"
          >
            Back
          </Link>
        </div>
      </div>

      {actionError && (
        <div className="ds-card border-red-200 bg-red-50/70 p-4 text-sm text-red-700">
          {actionError}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          <section className="ds-card p-6 space-y-4">
            <h2 className="text-base font-semibold text-[var(--text-primary)]">Booked Resources &amp; Services</h2>
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead>
                  <tr className="text-[11px] uppercase tracking-wider text-[var(--text-secondary)] border-b border-[var(--border-subtle)]">
                    <th className="py-2.5">Description</th>
                    <th className="py-2.5">Resource</th>
                    <th className="py-2.5 text-right">Qty</th>
                    <th className="py-2.5 text-right">Inclusive Price</th>
                    <th className="py-2.5 text-right">Included GST</th>
                    <th className="py-2.5 text-right">Final Amount</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {booking.items.map((it, i) => {
                    const lineTax = gstPreview?.items.find((p) => p.booking_item === it.id);
                    const taxAmt = lineTax && !lineTax.gst_rule_missing
                      ? (Number(lineTax.cgst_amount || 0) + Number(lineTax.sgst_amount || 0) + Number(lineTax.igst_amount || 0)).toFixed(2)
                      : null;
                    return (
                    <tr key={it.id || i}>
                      <td className="py-3 font-medium text-[var(--text-primary)]">{it.description}</td>
                      <td className="py-3 text-[var(--text-secondary)]">{it.resource_name || "—"}</td>
                      <td className="py-3 text-right">{it.quantity}</td>
                      <td className="py-3 text-right">₹{it.unit_price}</td>
                      <td className="py-3 text-right text-xs text-[var(--text-secondary)]">
                        {lineTax && !lineTax.gst_rule_missing ? (
                          <span>{lineTax.gst_rate}%<span className="block">₹{taxAmt}</span></span>
                        ) : "—"}
                      </td>
                      <td className="py-3 text-right font-semibold">
                        ₹{lineTax && !lineTax.gst_rule_missing && lineTax.line_total ? lineTax.line_total : it.line_total}
                      </td>
                    </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>

          <section className="ds-card p-6 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-[var(--border-subtle)] pb-3">
              <div>
                <h2 className="text-base font-semibold text-[var(--text-primary)]">
                  Billing Information
                </h2>
                <p className="text-xs text-[var(--text-secondary)]">
                  Linked GST invoices, billing status, and payment receipts.
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge status={booking.billing_status || "NOT_BILLED"} />
                <StatusBadge status={booking.payment_status || "UNPAID"} />
              </div>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div className="rounded-xl bg-[var(--bg-canvas)]/60 p-3 border border-[var(--border-subtle)]">
                <span className="text-[var(--text-secondary)]">Total Billed</span>
                <p className="text-sm font-bold text-[var(--text-primary)] mt-0.5">
                  ₹{booking.billed_amount || "0.00"}
                </p>
              </div>
              <div className="rounded-xl bg-[var(--bg-canvas)]/60 p-3 border border-[var(--border-subtle)]">
                <span className="text-[var(--text-secondary)]">Advance / Paid</span>
                <p className="text-sm font-bold text-[var(--accent-success)] mt-0.5">
                  ₹{booking.total_collected}
                </p>
              </div>
              <div className="rounded-xl bg-[var(--bg-canvas)]/60 p-3 border border-[var(--border-subtle)]">
                <span className="text-[var(--text-secondary)]">Booking Balance</span>
                <p className="text-sm font-bold text-[var(--accent-primary)] mt-0.5">
                  ₹{booking.outstanding_amount}
                </p>
              </div>
              <div className="rounded-xl bg-[var(--bg-canvas)]/60 p-3 border border-[var(--border-subtle)]">
                <span className="text-[var(--text-secondary)]">Linked Invoices</span>
                <p className="text-sm font-bold text-[var(--text-primary)] mt-0.5">
                  {booking.linked_invoices?.filter((i) => i.status !== "CANCELLED").length || 0}
                </p>
              </div>
            </div>

            {(!booking.linked_invoices ||
              booking.linked_invoices.filter((i) => i.status !== "CANCELLED").length === 0) &&
              !["CANCELLED", "NO_SHOW"].includes(booking.status) && (
                <div className="pt-1">
                  <Link to={`/invoices/new?booking=${booking.id}`}>
                    <PrimaryButton size="sm">
                      <FilePlus2 className="h-3.5 w-3.5" /> Generate Invoice from Booking
                    </PrimaryButton>
                  </Link>
                </div>
              )}

            {booking.linked_invoices && booking.linked_invoices.length > 0 && (
              <div className="space-y-2.5">
                {booking.linked_invoices.map((inv) => (
                  <div
                    key={inv.id}
                    className="rounded-2xl border border-[var(--border-subtle)] p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs"
                  >
                    <div className="space-y-0.5">
                      <div className="flex items-center gap-2">
                        <Link
                          to={`/invoices/${inv.id}`}
                          className="font-semibold text-[var(--accent-primary)] hover:underline text-sm"
                        >
                          {inv.invoice_number || inv.draft_reference}
                        </Link>
                        <StatusBadge status={inv.status} />
                      </div>
                      <p className="text-[var(--text-secondary)]">
                        Date: {inv.invoice_date} &bull; Total: ₹{inv.grand_total} &bull; Due: ₹
                        {inv.balance_due}
                      </p>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <Link to={`/invoices/${inv.id}`}>
                        <SecondaryButton size="sm">
                          <FileText className="h-3.5 w-3.5" /> View Invoice
                        </SecondaryButton>
                      </Link>
                      <SecondaryButton
                        size="sm"
                        onClick={() =>
                          downloadAuthenticatedFile(
                            `/invoices/${inv.id}/pdf/`,
                            `${(inv.invoice_number || inv.draft_reference).replace(/\//g, "_")}.pdf`
                          )
                        }
                      >
                        <FileDown className="h-3.5 w-3.5" /> PDF
                      </SecondaryButton>
                      {["ISSUED", "PARTIALLY_PAID"].includes(inv.status) &&
                        Number(inv.balance_due) > 0 && (
                          <PrimaryButton
                            size="sm"
                            onClick={() => {
                              setInvPayInvoiceId(inv.id);
                              setInvPayAmount(inv.balance_due);
                              setInvPayModalOpen(true);
                            }}
                          >
                            <CreditCard className="h-3.5 w-3.5" /> Record Payment
                          </PrimaryButton>
                        )}
                    </div>
                  </div>
                ))}
              </div>
            )}

            {booking.payments && booking.payments.length > 0 && (
              <div className="pt-3 border-t border-[var(--border-subtle)] space-y-2">
                <p className="text-xs font-semibold uppercase text-[var(--text-secondary)]">
                  Payment Receipts
                </p>
                <div className="space-y-1.5">
                  {booking.payments.map((p) => (
                    <div
                      key={p.id}
                      className="flex items-center justify-between text-xs rounded-xl bg-[var(--bg-canvas)]/50 px-3 py-2 border border-[var(--border-subtle)]"
                    >
                      <span>
                        <strong>{p.payment_reference}</strong> &bull; {p.payment_method} &bull;{" "}
                        <span className="text-[var(--accent-success)] font-semibold">
                          ₹{p.amount}
                        </span>
                      </span>
                      <button
                        type="button"
                        onClick={() =>
                          downloadAuthenticatedFile(
                            `/payments/${p.id}/receipt-pdf/`,
                            `${p.payment_reference}.pdf`
                          )
                        }
                        className="inline-flex items-center gap-1 font-semibold text-[var(--accent-primary)] hover:underline"
                      >
                        <FileDown className="h-3.5 w-3.5" /> Receipt
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </section>

          {booking.status === "CONFIRMED" && (
            <section className="bg-blue-50/60 rounded-xl border border-blue-200 p-5 space-y-3">
              <h2 className="text-base font-semibold text-blue-900">Check-In Operations</h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <input
                  type="number"
                  min={1}
                  placeholder={`Confirmed Guests (default ${booking.guest_count})`}
                  value={checkInGuests}
                  onChange={(e) => setCheckInGuests(e.target.value)}
                  className="rounded-lg border border-blue-300 bg-white px-3 py-2 text-sm"
                />
                <input
                  type="text"
                  placeholder="Check-in notes / ID details..."
                  value={checkInNotes}
                  onChange={(e) => setCheckInNotes(e.target.value)}
                  className="rounded-lg border border-blue-300 bg-white px-3 py-2 text-sm"
                />
              </div>
              <button
                type="button"
                onClick={() =>
                  runAction("check-in", {
                    ...(checkInGuests ? { confirmed_guest_count: Number(checkInGuests) } : {}),
                    check_in_notes: checkInNotes,
                  })
                }
                className="rounded-lg bg-blue-700 px-4 py-2 text-sm font-medium text-white hover:bg-blue-800"
              >
                Complete Check-In
              </button>
            </section>
          )}

          {booking.status === "CHECKED_IN" && (
            <section className="bg-teal-50/60 rounded-xl border border-teal-200 p-5 space-y-3">
              <h2 className="text-base font-semibold text-teal-900">Check-Out Operations</h2>
              <input
                type="text"
                placeholder="Check-out notes / room inspection..."
                value={checkOutNotes}
                onChange={(e) => setCheckOutNotes(e.target.value)}
                className="w-full rounded-lg border border-teal-300 bg-white px-3 py-2 text-sm"
              />
              <button
                type="button"
                onClick={() => runAction("check-out", { check_out_notes: checkOutNotes })}
                className="rounded-lg bg-teal-700 px-4 py-2 text-sm font-medium text-white hover:bg-teal-800"
              >
                Complete Check-Out
              </button>
            </section>
          )}

          {["ENQUIRY", "TENTATIVE", "CONFIRMED"].includes(booking.status) && (
            <section className="ds-card border-red-200 p-6 space-y-3">
              <h2 className="text-sm font-semibold text-red-700">Cancel Booking</h2>
              <div className="flex flex-col sm:flex-row gap-3">
                <input
                  type="text"
                  placeholder="Cancellation reason..."
                  value={cancelReason}
                  onChange={(e) => setCancelReason(e.target.value)}
                  className="ds-input flex-1"
                />
                <button
                  type="button"
                  onClick={() => runAction("cancel", { cancellation_reason: cancelReason })}
                  className="h-10 rounded-[var(--radius-pill)] bg-red-600 px-5 text-sm font-semibold text-white hover:bg-red-700 transition shrink-0"
                >
                  Cancel Booking
                </button>
              </div>
            </section>
          )}
        </div>

        <div className="space-y-6">
          <section className="ds-card p-6 space-y-4">
            <h2 className="text-base font-semibold text-[var(--text-primary)]">Booking Financial Ledger</h2>
            <div className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-[var(--text-secondary)]">Agreed Value (GST Inclusive)</span>
                <span className="font-semibold">₹{ledger?.agreed_value || booking.agreed_value}</span>
              </div>
              {gstPreview?.totals && Number(gstPreview.totals.grand_total) > 0 && (
                <>
                  <div className="flex justify-between text-xs text-[var(--text-secondary)]">
                    <span>Taxable Value</span>
                    <span>₹{Number(gstPreview.totals.taxable_amount || 0).toFixed(2)}</span>
                  </div>
                  <div className="flex justify-between text-xs text-[var(--text-secondary)]">
                    <span>Included GST (CGST+SGST+IGST)</span>
                    <span>
                      ₹{(
                        Number(gstPreview.totals.cgst_amount || 0) +
                        Number(gstPreview.totals.sgst_amount || 0) +
                        Number(gstPreview.totals.igst_amount || 0)
                      ).toFixed(2)}
                    </span>
                  </div>
                  <div className="flex justify-between font-semibold text-[var(--accent-primary)]">
                    <span>Final Booking Value (GST Incl.)</span>
                    <span>₹{Number(gstPreview.totals.grand_total).toFixed(2)}</span>
                  </div>
                </>
              )}
              <div className="flex justify-between">
                <span className="text-[var(--text-secondary)]">Advance Received</span>
                <span>₹{ledger?.advance_received || booking.advance_received}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-[var(--text-secondary)]">Additional Payments</span>
                <span>₹{ledger?.additional_received || booking.additional_received}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-[var(--text-secondary)]">Refunds</span>
                <span>₹{ledger?.refunded_amount || booking.refunded_amount}</span>
              </div>
              <div className="flex justify-between border-t border-[var(--border-subtle)] pt-2 font-bold text-[var(--text-primary)]">
                <span>Outstanding Balance</span>
                <span className="text-[var(--accent-primary)]">
                  ₹{ledger?.outstanding_amount || booking.outstanding_amount}
                </span>
              </div>
            </div>

            <form onSubmit={handlePayment} className="pt-3 border-t border-[var(--border-subtle)] space-y-2.5">
              <p className="text-xs font-semibold uppercase text-[var(--text-secondary)]">Record Ledger Entry</p>
              <select
                value={payType}
                onChange={(e) => setPayType(e.target.value)}
                className="ds-input py-1.5 text-xs"
              >
                <option value="ADVANCE">Advance</option>
                <option value="PARTIAL_PAYMENT">Partial Payment</option>
                <option value="FINAL_PAYMENT">Final Payment</option>
                <option value="REFUND">Refund</option>
              </select>
              <select
                value={payMethod}
                onChange={(e) => setPayMethod(e.target.value)}
                className="ds-input py-1.5 text-xs"
              >
                <option value="CASH">Cash</option>
                <option value="UPI">UPI</option>
                <option value="BANK_TRANSFER">Bank Transfer</option>
                <option value="CARD">Card</option>
              </select>
              <input
                type="number"
                step="0.01"
                min="0.01"
                required
                placeholder="Amount (₹)"
                value={payAmount}
                onChange={(e) => setPayAmount(e.target.value)}
                className="ds-input py-1.5 text-xs"
              />
              <input
                type="text"
                placeholder="Transaction Reference (optional)"
                value={payRef}
                onChange={(e) => setPayRef(e.target.value)}
                className="ds-input py-1.5 text-xs"
              />
              <button
                type="submit"
                className="w-full h-9 rounded-[var(--radius-pill)] bg-[var(--accent-primary)] text-xs font-semibold text-white hover:brightness-95 transition"
              >
                Record Entry
              </button>
            </form>

            {ledger && ledger.entries.length > 0 && (
              <div className="pt-3 border-t border-[var(--border-subtle)] space-y-2">
                <p className="text-xs font-semibold uppercase text-[var(--text-secondary)]">Payment History</p>
                <div className="space-y-2 max-h-60 overflow-y-auto">
                  {ledger.entries.map((entry) => (
                    <div key={entry.id} className="rounded-xl bg-[var(--bg-canvas)]/60 p-2.5 text-xs border border-[var(--border-subtle)]">
                      <div className="flex justify-between font-medium">
                        <span>{entry.entry_type.replace(/_/g, " ")}</span>
                        <span className="text-[var(--accent-success)] font-semibold">₹{entry.amount}</span>
                      </div>
                      <div className="text-[var(--text-secondary)] mt-0.5">
                        {entry.payment_method} {entry.transaction_reference && `• ${entry.transaction_reference}`}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </section>
        </div>
      </div>

      <Modal
        open={invPayModalOpen}
        onClose={() => setInvPayModalOpen(false)}
        title="Record Invoice Payment"
        subtitle="Allocate a payment to the linked GST invoice and generate a receipt."
        maxWidth="sm"
      >
        <form onSubmit={handleInvoicePayment} className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                Payment Type
              </label>
              <select
                value={invPayType}
                onChange={(e) => setInvPayType(e.target.value)}
                className="ds-input"
              >
                <option value="PARTIAL">Partial</option>
                <option value="FINAL">Final</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                Method
              </label>
              <select
                value={invPayMethod}
                onChange={(e) => setInvPayMethod(e.target.value)}
                className="ds-input"
              >
                <option value="UPI">UPI</option>
                <option value="CASH">Cash</option>
                <option value="BANK_TRANSFER">Bank Transfer</option>
                <option value="CARD">Card</option>
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
              Amount (₹)
            </label>
            <input
              type="number"
              step="0.01"
              min="0.01"
              required
              value={invPayAmount}
              onChange={(e) => setInvPayAmount(e.target.value)}
              className="ds-input"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
              Transaction Reference (Optional)
            </label>
            <input
              type="text"
              value={invPayTxId}
              onChange={(e) => setInvPayTxId(e.target.value)}
              placeholder="UTR / UPI ref"
              className="ds-input"
            />
          </div>
          <div className="flex justify-end gap-2.5 pt-2">
            <SecondaryButton onClick={() => setInvPayModalOpen(false)}>Cancel</SecondaryButton>
            <PrimaryButton type="submit" disabled={invPaySaving}>
              {invPaySaving ? "Saving..." : "Record Payment"}
            </PrimaryButton>
          </div>
        </form>
      </Modal>
    </div>
  );
}

import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, type Booking, type Invoice, type PaginatedResponse } from "../lib/api";
import { PageHeader, PrimaryButton, SecondaryButton } from "./ui";
import { GSTRateManager } from "./GSTRateManager";

interface PreviewLine {
  booking_item: number;
  item_code: string;
  description: string;
  sac_code: string;
  quantity: string;
  unit_price: string;
  discount_amount: string;
  gst_rate: string | null;
  taxable_value: string;
  cgst_amount: string | null;
  sgst_amount: string | null;
  igst_amount: string | null;
  line_total: string | null;
  gst_configuration_id: number | null;
  requires_supply_confirmation: boolean;
  gst_rule_missing: boolean;
}

interface BookingPreview {
  booking_reference: string;
  customer_name: string;
  customer_mobile: string;
  customer_address: string;
  customer_gstin: string;
  items: PreviewLine[];
  totals: Record<string, string>;
  advance_received: string;
  balance_due: string;
  existing_invoices: { id: number; invoice_number: string | null; draft_reference: string; status: string }[];
  can_generate: boolean;
}

const money = (value: string) => "₹" + Number(value || 0).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export function BookingPicker() {
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const navigate = useNavigate();
  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["billing-booking-picker", search, page],
    queryFn: () => apiFetch<PaginatedResponse<Booking>>(`/bookings/?search=${encodeURIComponent(search)}&page=${page}`),
  });
  return (
    <section className="ds-card p-4 space-y-3">
      <h2 className="font-semibold text-[var(--text-primary)]">Generate Invoice from Booking</h2>
      <p className="text-sm text-[var(--text-secondary)]">Search by booking reference, customer or mobile. Booking details and taxes will be loaded automatically.</p>
      <input className="ds-input" aria-label="Search bookings" placeholder="Search bookings…" value={search}
        onChange={e => { setSearch(e.target.value); setPage(1); }} />
      {isLoading && <p>Loading bookings…</p>}
      {isError && <p role="alert" className="text-red-700">{(error as Error).message}</p>}
      {data?.results.length === 0 && <p>No bookings found.</p>}
      <div className="divide-y divide-[var(--border-subtle)]">
        {data?.results.map(b => (
          <div key={b.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
            <div className="text-sm">
              <p className="font-medium">{b.booking_reference} · {b.customer_name} · {b.customer_mobile}</p>
              <p className="text-[var(--text-secondary)]">{b.booking_date} · {new Date(b.start_datetime).toLocaleDateString("en-IN")} – {new Date(b.end_datetime).toLocaleDateString("en-IN")} · {money(b.agreed_value)}</p>
              <p className="text-xs">{b.payment_status || "UNPAID"} · {b.billing_status || "NOT_BILLED"}</p>
            </div>
            <SecondaryButton size="sm" disabled={["CANCELLED", "NO_SHOW"].includes(b.status)}
              onClick={() => navigate(`/invoices/new?booking=${b.id}`)}>Review booking</SecondaryButton>
          </div>
        ))}
      </div>
      <div className="flex gap-2">
        <SecondaryButton size="sm" disabled={page === 1} onClick={() => setPage(p => p - 1)}>Previous</SecondaryButton>
        <SecondaryButton size="sm" disabled={!data?.next} onClick={() => setPage(p => p + 1)}>Next</SecondaryButton>
      </div>
    </section>
  );
}

export function BookingBilling({ bookingId }: { bookingId: string }) {
  const navigate = useNavigate();
  const client = useQueryClient();
  const [selected, setSelected] = useState<number[] | null>(null);
  const [saving, setSaving] = useState(false);
  const [failure, setFailure] = useState("");
  const [draftId, setDraftId] = useState<number | null>(null);
  const [confirmations, setConfirmations] = useState<Record<string, string>>({});
  const base = useQuery({
    queryKey: ["booking-billing-preview", bookingId],
    queryFn: () => apiFetch<BookingPreview>(`/invoices/booking-preview/?booking_id=${encodeURIComponent(bookingId)}`),
  });
  useEffect(() => { setSelected(null); setFailure(""); setDraftId(null); }, [bookingId]);
  const allIds = base.data?.items.map(i => i.booking_item) || [];
  const ids = selected ?? allIds;
  const partial = selected !== null && selected.length > 0 && selected.length < allIds.length;
  const subset = useQuery({
    queryKey: ["booking-billing-subset", bookingId, ids],
    queryFn: () => apiFetch<BookingPreview>(`/invoices/booking-preview/?booking_id=${encodeURIComponent(bookingId)}&${ids.map(id => `item_id=${id}`).join("&")}`),
    enabled: partial,
  });
  const preview = partial ? subset.data : base.data;
  const missingRule = Boolean(preview?.items.some(item => item.gst_rule_missing));
  const toggle = (id: number) => setSelected(prev => {
    const current = prev ?? allIds;
    return current.includes(id) ? current.filter(i => i !== id) : [...current, id];
  });
  const generate = async (issue: boolean) => {
    if (!preview || !ids.length || saving || draftId) return;
    setSaving(true); setFailure("");
    try {
      const draft = await apiFetch<Invoice>("/invoices/from-booking/", {
        method: "POST", body: JSON.stringify({ booking_id: Number(bookingId), booking_item_ids: ids, supply_confirmations: confirmations }),
      });
      setDraftId(draft.id);
      if (issue) {
        try {
          await apiFetch(`/invoices/${draft.id}/issue/`, { method: "POST" });
        } catch (err) {
          setFailure(`Draft saved, but issuing failed. ${(err as Error).message}`);
          return;
        }
      }
      await Promise.all([
        client.invalidateQueries({ queryKey: ["invoices"] }),
        client.invalidateQueries({ queryKey: ["pending-bills"] }),
        client.invalidateQueries({ queryKey: ["booking", bookingId] }),
      ]);
      navigate(`/invoices/${draft.id}`);
    } catch (err) { setFailure((err as Error).message); }
    finally { setSaving(false); }
  };
  return (
    <div className="space-y-5">
      <PageHeader title="Invoice from Booking" subtitle="Review the booking details and server-calculated taxes before generating." />
      <Link className="text-sm text-[var(--accent-primary)]" to="/invoices/new">← Choose another booking</Link>
      {base.isLoading && <p>Loading booking…</p>}
      {base.isError && <p role="alert" className="text-red-700">{(base.error as Error).message}</p>}
      {failure && <p role="alert" className="ds-card p-4 text-red-700">{failure} {draftId && <Link className="underline" to={`/invoices/${draftId}`}>Open saved draft</Link>}</p>}
      {base.data && <>
        <section className="ds-card p-4 space-y-1">
          <h2 className="font-semibold">{base.data.booking_reference} · {base.data.customer_name}</h2>
          <p className="text-sm">{base.data.customer_mobile} · {base.data.customer_gstin || "No GSTIN"}</p>
          <p className="text-sm text-[var(--text-secondary)]">{base.data.customer_address}</p>
          <Link className="text-sm text-[var(--accent-primary)]" to={`/bookings/${bookingId}`}>View booking</Link>
        </section>
        {base.data.existing_invoices.length > 0 && <section className="ds-card p-4">
          <h2 className="font-semibold">Existing invoices</h2>
          {base.data.existing_invoices.map(i => <Link key={i.id} className="block text-sm text-[var(--accent-primary)]" to={`/invoices/${i.id}`}>{i.invoice_number || i.draft_reference} · {i.status}</Link>)}
        </section>}
        <section className="ds-card p-4 space-y-3">
          <h2 className="font-semibold">Unbilled booking items</h2>
          {!allIds.length && <p>No unbilled items remain.</p>}
          {base.data.items.map(i => <div key={i.booking_item} className="border-b border-[var(--border-subtle)] pb-3 space-y-2">
            <label className="flex items-start gap-3">
            <input type="checkbox" checked={ids.includes(i.booking_item)} onChange={() => toggle(i.booking_item)} />
            <span className="text-sm"><strong>{i.description}</strong> · {i.item_code || "Custom"} · SAC {i.sac_code || "—"}
              <span className="block text-[var(--text-secondary)]">{i.quantity} × {money(i.unit_price)} (GST Incl.) · Discount {money(i.discount_amount)} · {i.gst_rule_missing ? "GST pending review" : `GST ${i.gst_rate}%`}</span>
              {i.cgst_amount !== null && i.sgst_amount !== null && i.igst_amount !== null && i.line_total !== null && <>
                <span className="block">Taxable {money(i.taxable_value)} · CGST {money(i.cgst_amount)} · SGST {money(i.sgst_amount)} · IGST {money(i.igst_amount)}</span>
                <strong className="block text-[var(--accent-primary)]">Final Amount (GST Incl.) {money(i.line_total)}</strong>
              </>}
            </span>
            </label>
            {i.gst_rule_missing && <div className="flex flex-wrap items-center gap-3 text-sm text-amber-800">
              <p>No approved GST rule applies. Review the service’s GST setup before billing.</p>
              {i.gst_configuration_id && <GSTRateManager configurationId={i.gst_configuration_id} />}
            </div>}
            {i.requires_supply_confirmation && ids.includes(i.booking_item) && <label className="field-label">
              Manager’s supply classification reason
              <input className="ds-input" maxLength={255} value={confirmations[String(i.booking_item)] || ""}
                onChange={e => setConfirmations(prev => ({ ...prev, [i.booking_item]: e.target.value }))}
                placeholder="Record the reviewed classification and basis" />
            </label>}
          </div>)}
          {partial && subset.isLoading && <p>Calculating selected items…</p>}
          {partial && subset.isError && <p role="alert">{(subset.error as Error).message}</p>}
          {missingRule && <p className="text-sm text-amber-800">The selected items need approved GST rates before the final total can be calculated.</p>}
          {preview && ids.length > 0 && !missingRule && <dl className="grid grid-cols-2 gap-2 text-sm">
            {Object.entries({ "Subtotal": preview.totals.subtotal_amount, "Discount": preview.totals.discount_amount,
              "Taxable": preview.totals.taxable_amount, "CGST": preview.totals.cgst_amount,
              "SGST": preview.totals.sgst_amount, "IGST": preview.totals.igst_amount,
              "Round off": preview.totals.round_off_amount, "Grand total": preview.totals.grand_total,
              "Advance applied": preview.advance_received, "Balance due": preview.balance_due }).map(([label, val]) =>
              <div key={label} className="flex justify-between gap-2"><dt>{label}</dt><dd className="font-medium">{money(val)}</dd></div>)}
          </dl>}
          <div className="flex flex-wrap gap-2">
            <SecondaryButton disabled={saving || !!draftId || !ids.length || !preview || missingRule || !base.data.can_generate} onClick={() => void generate(false)}>Save Draft</SecondaryButton>
            <PrimaryButton disabled={saving || !!draftId || !ids.length || !preview || missingRule || !base.data.can_generate} onClick={() => void generate(true)}>{saving ? "Generating…" : "Generate & Finalize Invoice"}</PrimaryButton>
          </div>
        </section>
      </>}
    </div>
  );
}

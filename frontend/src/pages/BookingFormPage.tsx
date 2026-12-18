import { useEffect, useState, type FormEvent } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Plus, Trash2 } from "lucide-react";
import { PageHeader } from "../components/ui";
import {
  apiFetch,
  type Booking,
  type BookingItem,
  type Customer,
  type PaginatedResponse,
  type ResourceAvailabilityItem,
  type Service,
} from "../lib/api";

export function BookingFormPage() {
  const { id } = useParams();
  const isEdit = Boolean(id);
  const navigate = useNavigate();

  const [useNewCustomer, setUseNewCustomer] = useState(false);
  const [customerId, setCustomerId] = useState<string>("");
  const [newCustomerName, setNewCustomerName] = useState("");
  const [newCustomerMobile, setNewCustomerMobile] = useState("");

  const [bookingKind, setBookingKind] = useState("OVERNIGHT");
  const [bookingScope, setBookingScope] = useState("INDIVIDUAL");
  const [statusVal, setStatusVal] = useState("CONFIRMED");
  const [startDatetime, setStartDatetime] = useState(() => {
    const d = new Date();
    d.setHours(12, 0, 0, 0);
    return d.toISOString().slice(0, 16);
  });
  const [endDatetime, setEndDatetime] = useState(() => {
    const d = new Date(Date.now() + 86400000);
    d.setHours(10, 0, 0, 0);
    return d.toISOString().slice(0, 16);
  });
  const [guestCount, setGuestCount] = useState(2);
  const [specialRequirements, setSpecialRequirements] = useState("");
  const [internalNotes, setInternalNotes] = useState("");
  const [items, setItems] = useState<BookingItem[]>([
    { description: "", quantity: "1.00", unit_price: "0.00", resource: null, service: null },
  ]);
  const [advanceAmount, setAdvanceAmount] = useState("");
  const [advanceMethod, setAdvanceMethod] = useState("CASH");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const { data: existingBooking } = useQuery({
    queryKey: ["booking", id],
    queryFn: () => apiFetch<Booking>(`/bookings/${id}/`),
    enabled: isEdit,
  });

  const { data: customers } = useQuery({
    queryKey: ["customers-list"],
    queryFn: () => apiFetch<PaginatedResponse<Customer>>("/customers/"),
  });

  const { data: services } = useQuery({
    queryKey: ["services-list"],
    queryFn: () => apiFetch<PaginatedResponse<Service>>("/services/?is_active=true"),
  });

  const { data: availability } = useQuery({
    queryKey: ["availability-check", startDatetime, endDatetime],
    queryFn: () =>
      apiFetch<{ resources: ResourceAvailabilityItem[] }>(
        `/resources/availability/?start_datetime=${encodeURIComponent(
          new Date(startDatetime).toISOString()
        )}&end_datetime=${encodeURIComponent(new Date(endDatetime).toISOString())}`
      ),
    enabled: Boolean(startDatetime && endDatetime && endDatetime > startDatetime),
  });

  const [previewItems, setPreviewItems] = useState<BookingItem[]>([]);
  useEffect(() => {
    const timer = setTimeout(() => setPreviewItems(items), 300);
    return () => clearTimeout(timer);
  }, [items]);
  const categoryFor = (item: BookingItem) =>
    availability?.resources.find(r => r.id === item.resource)?.service_category ||
    services?.results.find(s => s.id === item.service)?.category || item.service_category || null;
  const { data: taxPreview } = useQuery({
    queryKey: ["booking-form-tax", previewItems, availability, services],
    enabled: previewItems.length > 0 && Boolean(availability || services),
    queryFn: () => apiFetch<{ lines: { cgst_amount: string; sgst_amount: string; igst_amount: string; line_total: string; gst_rate: string; gst_rule_missing: boolean }[] }>("/gst/calculate/", {
      method: "POST", body: JSON.stringify({ items: previewItems.map(item => ({
        service_category: categoryFor(item), quantity: item.quantity || "1", unit_price: item.unit_price || "0",
        discount_amount: item.discount_amount || "0", sac_code: "",
      })) }),
    }),
  });

  useEffect(() => {
    if (existingBooking) {
      setCustomerId(String(existingBooking.customer));
      setBookingKind(existingBooking.booking_kind);
      setBookingScope(existingBooking.booking_scope);
      setStatusVal(existingBooking.status);
      setStartDatetime(existingBooking.start_datetime.slice(0, 16));
      setEndDatetime(existingBooking.end_datetime.slice(0, 16));
      setGuestCount(existingBooking.guest_count);
      setSpecialRequirements(existingBooking.special_requirements);
      setInternalNotes(existingBooking.internal_notes);
      setItems(existingBooking.items);
    }
  }, [existingBooking]);

  const addItem = () => {
    setItems((prev) => [
      ...prev,
      { description: "", quantity: "1.00", unit_price: "0.00", resource: null, service: null },
    ]);
  };

  const removeItem = (idx: number) => {
    setItems((prev) => prev.filter((_, i) => i !== idx));
  };

  const updateItem = (idx: number, patch: Partial<BookingItem>) => {
    setItems((prev) => prev.map((it, i) => (i === idx ? { ...it, ...patch } : it)));
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const payload: Record<string, unknown> = {
        booking_kind: bookingKind,
        booking_scope: bookingScope,
        status: statusVal,
        start_datetime: new Date(startDatetime).toISOString(),
        end_datetime: new Date(endDatetime).toISOString(),
        guest_count: Number(guestCount),
        special_requirements: specialRequirements,
        internal_notes: internalNotes,
        items: items.map((it) => ({
          service: it.service || null,
          resource: it.resource || null,
          description: it.description,
          quantity: it.quantity,
          unit_price: it.unit_price,
          discount_amount: it.discount_amount || "0.00",
        })),
      };

      if (isEdit && existingBooking?.linked_invoices?.some(i => i.status !== "CANCELLED")) delete payload.items;
      if (!isEdit) {
        if (useNewCustomer) {
          payload.new_customer = { name: newCustomerName, mobile: newCustomerMobile };
        } else {
          payload.customer = Number(customerId);
        }
        if (advanceAmount && Number(advanceAmount) > 0) {
          payload.initial_advance = {
            amount: advanceAmount,
            payment_method: advanceMethod,
          };
        }
      }

      const saved = await apiFetch<Booking>(
        isEdit ? `/bookings/${id}/` : "/bookings/",
        {
          method: isEdit ? "PATCH" : "POST",
          body: JSON.stringify(payload),
        }
      );
      navigate(`/bookings/${saved.id}`);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title={isEdit ? `Edit Booking ${existingBooking?.booking_reference || ""}` : "Create New Booking"}
        subtitle="Enter guest details, select services and review the reservation before saving." />

      {error && (
        <div className="ds-card border-red-200 bg-red-50/70 p-4 text-sm text-red-700">
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="ds-card p-4 sm:p-7 space-y-7">
        <div className="section-heading"><span>01</span><div><h2>Guest &amp; reservation</h2><p>Choose the guest and booking dates.</p></div></div>
        {!isEdit && (
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <label className="text-sm font-semibold text-[var(--text-primary)]">Customer</label>
              <button
                type="button"
                onClick={() => setUseNewCustomer((v) => !v)}
                className="text-xs font-semibold text-[var(--accent-primary)] hover:underline"
              >
                {useNewCustomer ? "Select Existing Customer" : "+ Quick Create New Customer"}
              </button>
            </div>
            {useNewCustomer ? (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <input
                  type="text"
                  required
                  placeholder="Customer Full Name"
                  value={newCustomerName}
                  onChange={(e) => setNewCustomerName(e.target.value)}
                  className="ds-input"
                />
                <input
                  type="text"
                  required
                  placeholder="10-digit Mobile Number"
                  value={newCustomerMobile}
                  onChange={(e) => setNewCustomerMobile(e.target.value)}
                  className="ds-input"
                />
              </div>
            ) : (
              <select
                required
                value={customerId}
                onChange={(e) => setCustomerId(e.target.value)}
                className="ds-input"
              >
                <option value="">-- Select Customer --</option>
                {customers?.results.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} ({c.mobile})
                  </option>
                ))}
              </select>
            )}
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">Booking Kind</label>
            <select
              value={bookingKind}
              onChange={(e) => setBookingKind(e.target.value)}
              className="ds-input"
            >
              <option value="OVERNIGHT">Overnight Stay</option>
              <option value="DAY_PICNIC">Day Picnic</option>
              <option value="EVENT">Event / Hall / Lawn</option>
              <option value="CATERING">Food &amp; Catering</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">Scope</label>
            <select
              value={bookingScope}
              onChange={(e) => setBookingScope(e.target.value)}
              className="ds-input"
            >
              <option value="INDIVIDUAL">Individual</option>
              <option value="GROUP">Group</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">Status</label>
            <select
              value={statusVal}
              onChange={(e) => setStatusVal(e.target.value)}
              className="ds-input"
            >
              <option value="ENQUIRY">Enquiry</option>
              <option value="TENTATIVE">Tentative</option>
              <option value="CONFIRMED">Confirmed</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">Start Date/Time</label>
            <input
              type="datetime-local"
              required
              value={startDatetime}
              onChange={(e) => setStartDatetime(e.target.value)}
              className="ds-input"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">End Date/Time</label>
            <input
              type="datetime-local"
              required
              value={endDatetime}
              onChange={(e) => setEndDatetime(e.target.value)}
              className="ds-input"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">Guests</label>
            <input
              type="number"
              min={1}
              required
              value={guestCount}
              onChange={(e) => setGuestCount(Number(e.target.value))}
              className="ds-input"
            />
          </div>
        </div>

        <div className="space-y-4 border-t border-[var(--border-subtle)] pt-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="section-heading"><span>02</span><div><h2>Resources &amp; services</h2><p>Add accommodation, food or other services.</p></div></div>
            <button
              type="button"
              onClick={addItem}
              className="inline-flex items-center gap-1 text-xs font-semibold text-[var(--accent-primary)] hover:underline"
            >
              <Plus className="h-3.5 w-3.5" /> Add Item
            </button>
          </div>
          {items.map((item, idx) => (
            <div key={idx} className="booking-line-card">
              <div className="flex items-center justify-between mb-3">
                <strong className="text-sm">Item {idx + 1}</strong>
                <button type="button" aria-label={`Remove item ${idx + 1}`} onClick={() => removeItem(idx)}
                  disabled={items.length === 1} className="text-red-700 disabled:opacity-30"><Trash2 size={17} /></button>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-3">
              <label className="field-label">Resource
              <select
                value={item.resource || ""}
                onChange={(e) => {
                  const resId = e.target.value ? Number(e.target.value) : null;
                  const res = availability?.resources.find((r) => r.id === resId);
                  updateItem(idx, {
                    resource: resId,
                    service: res?.service || null,
                    description: res ? res.name : item.description,
                    unit_price: res ? res.base_rate : item.unit_price,
                  });
                }}
                className="ds-input"
              >
                <option value="">-- Resource (Optional) --</option>
                {availability?.resources.map((r) => (
                  <option key={r.id} value={r.id} disabled={!r.is_available}>
                    {r.name} ({r.resource_type}) {r.is_available ? "✓" : `✗ ${r.conflict_reason}`}
                  </option>
                ))}
              </select></label>
              <label className="field-label">Service
              <select
                value={item.service || ""}
                disabled={Boolean(availability?.resources.find(r => r.id === item.resource)?.service)}
                onChange={(e) => {
                  const svcId = e.target.value ? Number(e.target.value) : null;
                  const svc = services?.results.find((s) => s.id === svcId);
                  updateItem(idx, {
                    service: svcId,
                    description: svc ? svc.name : item.description,
                    unit_price: svc ? svc.base_price : item.unit_price,
                  });
                }}
                className="ds-input"
              >
                <option value="">-- Service (Optional) --</option>
                {services?.results.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name} (₹{s.base_price})
                  </option>
                ))}
              </select></label>
              <label className="field-label">Description
              <input
                type="text"
                required
                placeholder="Description"
                value={item.description}
                onChange={(e) => updateItem(idx, { description: e.target.value })}
                className="ds-input"
              /></label>
              <label className="field-label">Quantity
              <input
                type="number"
                step="0.01"
                min="0.01"
                required
                value={item.quantity}
                onChange={(e) => updateItem(idx, { quantity: e.target.value })}
                className="ds-input"
              /></label>
              <label className="field-label">Unit price before GST (₹)
              <input
                type="number"
                step="0.01"
                min="0"
                required
                value={item.unit_price}
                onChange={(e) => updateItem(idx, { unit_price: e.target.value })}
                className="ds-input"
              /></label>
              <label className="field-label">Line discount (₹)
              <input type="number" min="0" step="0.01" aria-label="Line discount" placeholder="Discount"
                value={item.discount_amount || "0.00"} onChange={e => updateItem(idx, { discount_amount: e.target.value })}
                className="ds-input" /></label>
              </div>
              {taxPreview?.lines[idx] && <div className="mt-3 text-sm text-[var(--text-secondary)]">
                {taxPreview.lines[idx].gst_rule_missing ? "GST unavailable. Link a service with an approved GST rule." : <>
                  GST {taxPreview.lines[idx].gst_rate}% · CGST ₹{taxPreview.lines[idx].cgst_amount} · SGST ₹{taxPreview.lines[idx].sgst_amount} · IGST ₹{taxPreview.lines[idx].igst_amount}
                  <strong className="ml-2 text-[var(--text-primary)]">Total with GST ₹{taxPreview.lines[idx].line_total}</strong>
                </>}
              </div>}
            </div>
          ))}
        </div>

        <div className="section-heading border-t border-[var(--border-subtle)] pt-6"><span>03</span><div><h2>Payment &amp; notes</h2><p>Record an advance and any special requirements.</p></div></div>
        {!isEdit && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-4 border-t border-[var(--border-subtle)]">
            <div>
              <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                Initial Advance (₹, optional)
              </label>
              <input
                type="number"
                step="0.01"
                min="0"
                value={advanceAmount}
                onChange={(e) => setAdvanceAmount(e.target.value)}
                className="ds-input"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                Payment Method
              </label>
              <select
                value={advanceMethod}
                onChange={(e) => setAdvanceMethod(e.target.value)}
                className="ds-input"
              >
                <option value="CASH">Cash</option>
                <option value="UPI">UPI</option>
                <option value="BANK_TRANSFER">Bank Transfer</option>
                <option value="CARD">Card</option>
              </select>
            </div>
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <textarea
            rows={2}
            aria-label="Special requirements" placeholder="Special requirements..."
            value={specialRequirements}
            onChange={(e) => setSpecialRequirements(e.target.value)}
            className="ds-input"
          />
          <textarea
            rows={2}
            aria-label="Internal staff notes" placeholder="Internal staff notes..."
            value={internalNotes}
            onChange={(e) => setInternalNotes(e.target.value)}
            className="ds-input"
          />
        </div>

        <div className="flex justify-end gap-3">
          <button
            type="button"
            onClick={() => navigate("/bookings")}
            className="h-10 rounded-[var(--radius-pill)] border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-5 text-sm font-medium text-[var(--text-primary)] hover:bg-[var(--bg-canvas)] transition"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={submitting}
            className="h-10 rounded-[var(--radius-pill)] bg-[var(--accent-primary)] px-6 text-sm font-semibold text-white hover:brightness-95 disabled:opacity-60 transition"
          >
            {submitting ? "Saving..." : isEdit ? "Save Changes" : "Create Booking"}
          </button>
        </div>
      </form>
    </div>
  );
}

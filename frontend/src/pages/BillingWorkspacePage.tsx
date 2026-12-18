import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, CalendarCheck, Keyboard, Plus, Trash2 } from "lucide-react";
import { BookingBilling, BookingPicker } from "../components/BookingBilling";
import { ServiceCategoryCardGrid } from "../components/ServiceCategoryCardGrid";
import { InvoiceSummary } from "../components/InvoiceSummary";
import { FormSection, PageHeader, PrimaryButton, SecondaryButton } from "../components/ui";
import {
  apiFetch,
  type Booking,
  type Customer,
  type Invoice,
  type InvoiceItem,
  type PaginatedResponse,
  type Service,
  type ServiceCategoryRecord,
} from "../lib/api";

interface BackendCalcResponse {
  lines: {
    taxable_value: string;
    gst_rate: string;
    cgst_amount: string;
    sgst_amount: string;
    igst_amount: string;
    total_tax: string;
    line_total: string;
    itc_eligible: boolean;
    itc_warning_message: string;
    sac_code: string;
    gst_rule_missing?: boolean;
  }[];
  summary: {
    taxable_amount: string;
    cgst_amount: string;
    sgst_amount: string;
    igst_amount: string;
    total_tax: string;
    grand_total: string;
  };
}

interface WorkspaceItem extends InvoiceItem {
  service_category?: number | null;
  item_code?: string;
  is_tax_overridden?: boolean;
  tax_override_reason?: string;
  supply_confirmation_reason?: string;
}

export function BillingWorkspacePage() {
  const [params] = useSearchParams();
  const bookingId = params.get("booking");
  return bookingId ? <BookingBilling key={bookingId} bookingId={bookingId} /> : <StandaloneBillingWorkspace />;
}

function StandaloneBillingWorkspace() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const bookingIdParam = searchParams.get("booking");
  const isPartialBilling = searchParams.get("partial") === "1";
  const serviceSearchRef = useRef<HTMLInputElement>(null);
  const [prefilledBookingId, setPrefilledBookingId] = useState<number | null>(null);

  const [useNewCustomer, setUseNewCustomer] = useState(false);
  const [customerId, setCustomerId] = useState("");
  const [newCustomerName, setNewCustomerName] = useState("");
  const [newCustomerMobile, setNewCustomerMobile] = useState("");
  const [newCustomerGstin, setNewCustomerGstin] = useState("");

  const [invoiceDate, setInvoiceDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [placeOfSupplyCode, setPlaceOfSupplyCode] = useState("27");
  const [advanceReceived, setAdvanceReceived] = useState("0.00");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [calcResult, setCalcResult] = useState<BackendCalcResponse | null>(null);
  const [selectedCategory, setSelectedCategory] = useState<ServiceCategoryRecord | null>(null);
  const [draftServiceId, setDraftServiceId] = useState("");
  const [draftItemCode, setDraftItemCode] = useState("");
  const [draftSacCode, setDraftSacCode] = useState("");
  const [draftGstRate, setDraftGstRate] = useState("0.00");
  const [draftDesc, setDraftDesc] = useState("");
  const [draftQty, setDraftQty] = useState("1.00");
  const [draftPrice, setDraftPrice] = useState("0.00");
  const [draftDiscount, setDraftDiscount] = useState("0.00");

  const [items, setItems] = useState<WorkspaceItem[]>([
    {
      service: null,
      service_category: null,
      item_code: "",
      description: "",
      sac_code: "",
      quantity: "1.00",
      unit_price: "0.00",
      discount_amount: "0.00",
      gst_rate: "0.00",
      is_tax_inclusive: false,
      is_tax_overridden: false,
      tax_override_reason: "",
    },
  ]);

  const { data: customers } = useQuery({
    queryKey: ["customers-billing"],
    queryFn: () => apiFetch<PaginatedResponse<Customer>>("/customers/"),
  });

  const { data: categories, isLoading: categoriesLoading } = useQuery({
    queryKey: ["gst-categories-billing"],
    queryFn: () => apiFetch<PaginatedResponse<ServiceCategoryRecord>>("/gst/categories/?is_active=true"),
  });

  const { data: services } = useQuery({
    queryKey: ["services-billing"],
    queryFn: () => apiFetch<PaginatedResponse<Service>>("/services/?is_active=true"),
  });

  const { data: linkedBooking } = useQuery({
    queryKey: ["booking-for-billing", bookingIdParam],
    queryFn: () => apiFetch<Booking>(`/bookings/${bookingIdParam}/`),
    enabled: Boolean(bookingIdParam),
  });

  useEffect(() => {
    if (!linkedBooking || prefilledBookingId === linkedBooking.id) return;
    setPrefilledBookingId(linkedBooking.id);
    setUseNewCustomer(false);
    setCustomerId(String(linkedBooking.customer));
    if (linkedBooking.customer_state_code) {
      setPlaceOfSupplyCode(linkedBooking.customer_state_code);
    }
    const alreadyAppliedAdv = (linkedBooking.linked_invoices || [])
      .filter((inv) => inv.status !== "CANCELLED")
      .reduce((acc, inv) => acc + Number(inv.advance_received || 0), 0);
    const remainingAdv = Math.max(0, Number(linkedBooking.advance_received || 0) - alreadyAppliedAdv);
    setAdvanceReceived(remainingAdv.toFixed(2));
    if (linkedBooking.special_requirements) {
      setNotes(linkedBooking.special_requirements);
    }
    if (linkedBooking.items.length > 0) {
      setItems(
        linkedBooking.items.map((bi) => ({
          service: bi.service || null,
          service_category: bi.service_category || null,
          description: bi.description,
          sac_code: "",
          quantity: bi.quantity || "1.00",
          unit_price: bi.unit_price || "0.00",
          discount_amount: "0.00",
          gst_rate: "0.00",
          is_tax_inclusive: false,
          is_tax_overridden: false,
          tax_override_reason: "",
        }))
      );
    }
  }, [linkedBooking, prefilledBookingId]);

  const selectedCustomer = customers?.results.find((c) => String(c.id) === customerId);

  // Authoritative backend GST calculation preview
  useEffect(() => {
    const timer = setTimeout(async () => {
      try {
        const res = await apiFetch<BackendCalcResponse>("/gst/calculate/", {
          method: "POST",
          body: JSON.stringify({
            customer_state_code: selectedCustomer?.state_code || "27",
            customer_gstin: useNewCustomer ? newCustomerGstin : selectedCustomer?.gstin || "",
            explicit_place_of_supply: placeOfSupplyCode || undefined,
            invoice_date: invoiceDate,
            items: items.map((it) => ({
              service_category: it.service_category || null,
              sac_code: it.sac_code || "",
              quantity: it.quantity || "1.00",
              unit_price: it.unit_price || "0.00",
              discount_amount: it.discount_amount || "0.00",
              is_tax_inclusive: Boolean(it.is_tax_inclusive),
              is_tax_overridden: Boolean(it.is_tax_overridden),
              ...(it.is_tax_overridden ? { gst_rate: it.gst_rate } : {}),
            })),
          }),
        });
        setCalcResult(res);
      } catch {
        // Ignore transient preview errors while typing
      }
    }, 200);
    return () => clearTimeout(timer);
  }, [items, placeOfSupplyCode, invoiceDate, customerId, useNewCustomer, newCustomerGstin, selectedCustomer]);

  // Keyboard shortcuts for fast reception billing
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "F2") {
        e.preventDefault();
        serviceSearchRef.current?.focus();
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
        e.preventDefault();
        void submitInvoice(false);
      } else if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
        e.preventDefault();
        void submitInvoice(true);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  });

  const addEmptyRow = () => {
    setItems((prev) => [
      ...prev,
      {
        service: null,
        service_category: null,
        item_code: "",
        description: "",
        sac_code: "",
        quantity: "1.00",
        unit_price: "0.00",
        discount_amount: "0.00",
        gst_rate: "0.00",
        is_tax_inclusive: false,
        is_tax_overridden: false,
        tax_override_reason: "",
      },
    ]);
  };

  const handleSelectCard = (cat: ServiceCategoryRecord) => {
    const catServices = (services?.results || []).filter((s) => s.category === cat.id);
    const firstSvc = catServices[0] || null;
    setSelectedCategory(cat);
    setDraftServiceId(firstSvc ? String(firstSvc.id) : "");
    setDraftItemCode(firstSvc ? firstSvc.code : cat.code);
    setDraftSacCode(firstSvc?.sac_code || cat.gst_summary?.sac_code || "");
    setDraftGstRate(firstSvc?.default_gst_rate || cat.gst_summary?.gst_rate || "0.00");
    setDraftDesc(firstSvc ? firstSvc.name : cat.name);
    setDraftQty("1.00");
    setDraftPrice(firstSvc ? firstSvc.base_price : cat.starting_price || "0.00");
    setDraftDiscount("0.00");
  };

  const handleDraftServiceChange = (svcIdStr: string) => {
    setDraftServiceId(svcIdStr);
    const svc = (services?.results || []).find((s) => String(s.id) === svcIdStr);
    if (!svc) return;
    setDraftItemCode(svc.code);
    setDraftSacCode(svc.sac_code || selectedCategory?.gst_summary?.sac_code || "");
    setDraftGstRate(svc.default_gst_rate || selectedCategory?.gst_summary?.gst_rate || "0.00");
    setDraftDesc(svc.name);
    setDraftPrice(svc.base_price || "0.00");
  };

  const handleAddSelectedCategory = () => {
    if (!selectedCategory) return;
    setItems((prev) => [
      ...prev.filter((r) => r.description.trim() !== "" || Number(r.unit_price) > 0),
      {
        service: draftServiceId ? Number(draftServiceId) : null,
        service_category: selectedCategory.id,
        item_code: draftItemCode,
        description: draftDesc || selectedCategory.name,
        sac_code: draftSacCode || selectedCategory.gst_summary?.sac_code || "",
        quantity: draftQty || "1.00",
        unit_price: draftPrice || "0.00",
        discount_amount: draftDiscount || "0.00",
        gst_rate: draftGstRate || selectedCategory.gst_summary?.gst_rate || "0.00",
        is_tax_inclusive: false,
        is_tax_overridden: false,
        tax_override_reason: "",
      },
    ]);
    setSelectedCategory(null);
  };

  const updateRow = (idx: number, patch: Partial<WorkspaceItem>) => {
    setItems((prev) => prev.map((r, i) => (i === idx ? { ...r, ...patch } : r)));
  };

  const handleRowServiceChange = (idx: number, svcId: number | null) => {
    if (!svcId) {
      updateRow(idx, { service: null });
      return;
    }
    const svc = (services?.results || []).find((s) => s.id === svcId);
    if (!svc) {
      updateRow(idx, { service: svcId });
      return;
    }
    const cat = (categories?.results || []).find((c) => c.id === svc.category);
    updateRow(idx, {
      service: svc.id,
      service_category: svc.category ?? null,
      item_code: svc.code,
      sac_code: svc.sac_code || cat?.gst_summary?.sac_code || "",
      description: svc.name,
      unit_price: svc.base_price || "0.00",
      gst_rate: svc.default_gst_rate || cat?.gst_summary?.gst_rate || "0.00",
    });
  };

  const handleRowCategoryChange = (idx: number, catId: number | null) => {
    if (!catId) {
      updateRow(idx, { service_category: null });
      return;
    }
    const cat = (categories?.results || []).find((c) => c.id === catId);
    const firstSvc = (services?.results || []).find((s) => s.category === catId);
    const current = items[idx];
    updateRow(idx, {
      service_category: catId,
      ...(firstSvc && !current?.service
        ? {
            service: firstSvc.id,
            item_code: firstSvc.code,
            description: current?.description || firstSvc.name,
            unit_price: Number(current?.unit_price) > 0 ? current.unit_price : firstSvc.base_price,
            sac_code: firstSvc.sac_code || cat?.gst_summary?.sac_code || "",
            gst_rate: firstSvc.default_gst_rate || cat?.gst_summary?.gst_rate || "0.00",
          }
        : {
            sac_code: current?.sac_code || cat?.gst_summary?.sac_code || "",
            gst_rate: cat?.gst_summary?.gst_rate || current?.gst_rate || "0.00",
            ...(Number(current?.unit_price) === 0 && cat?.starting_price
              ? { unit_price: cat.starting_price }
              : {}),
          }),
    });
  };

  const handleRowItemCodeChange = (idx: number, rawCode: string) => {
    const normalized = rawCode.trim().toUpperCase();
    if (!normalized) {
      updateRow(idx, { item_code: rawCode });
      return;
    }

    const matchedService = (services?.results || []).find(
      (s) => s.code.toUpperCase() === normalized
    );
    if (matchedService) {
      const cat = (categories?.results || []).find((c) => c.id === matchedService.category);
      updateRow(idx, {
        item_code: rawCode,
        service: matchedService.id,
        service_category: matchedService.category ?? null,
        description: matchedService.name,
        sac_code: matchedService.sac_code || cat?.gst_summary?.sac_code || "",
        unit_price: matchedService.base_price || "0.00",
        gst_rate: matchedService.default_gst_rate || cat?.gst_summary?.gst_rate || "0.00",
      });
      return;
    }

    const matchedCategory = (categories?.results || []).find(
      (c) =>
        c.code.toUpperCase() === normalized ||
        (c.gst_summary?.sac_code || "").toUpperCase() === normalized
    );
    if (matchedCategory) {
      const firstSvc = (services?.results || []).find((s) => s.category === matchedCategory.id);
      const current = items[idx];
      updateRow(idx, {
        item_code: rawCode,
        service_category: matchedCategory.id,
        sac_code: matchedCategory.gst_summary?.sac_code || firstSvc?.sac_code || normalized,
        gst_rate: matchedCategory.gst_summary?.gst_rate || firstSvc?.default_gst_rate || "0.00",
        ...(Number(current?.unit_price) === 0 && (firstSvc?.base_price || matchedCategory.starting_price)
          ? { unit_price: firstSvc?.base_price || matchedCategory.starting_price || "0.00" }
          : {}),
      });
      return;
    }

    const matchedBySac = (services?.results || []).find(
      (s) => (s.sac_code || "").toUpperCase() === normalized
    );
    if (matchedBySac) {
      const current = items[idx];
      updateRow(idx, {
        item_code: rawCode,
        service_category: current?.service_category ?? matchedBySac.category ?? null,
        sac_code: matchedBySac.sac_code || normalized,
        gst_rate: matchedBySac.default_gst_rate || "0.00",
      });
      return;
    }

    updateRow(idx, { item_code: rawCode });
  };

  const removeRow = (idx: number) => {
    setItems((prev) => (prev.length > 1 ? prev.filter((_, i) => i !== idx) : prev));
  };

  const submitInvoice = async (issueImmediately: boolean) => {
    if (saving) return;
    if (!useNewCustomer && !customerId) {
      setError("Please select a customer or enter new customer details.");
      return;
    }
    setError("");
    setSaving(true);
    try {
      const payload: Record<string, unknown> = {
        invoice_date: invoiceDate,
        place_of_supply_state_code: placeOfSupplyCode,
        advance_received: advanceReceived || "0.00",
        notes,
        ...(linkedBooking ? { booking: linkedBooking.id } : {}),
        ...(isPartialBilling ? { allow_additional: true } : {}),
        items: items.map((it) => ({
          service: it.service || null,
          service_category: it.service_category || null,
          description: it.description,
          sac_code: it.sac_code,
          quantity: it.quantity,
          unit_price: it.unit_price,
          discount_amount: it.discount_amount,
          is_tax_inclusive: it.is_tax_inclusive,
          is_tax_overridden: Boolean(it.is_tax_overridden),
          tax_override_reason: it.tax_override_reason || "",
          supply_confirmation_reason: it.supply_confirmation_reason || "",
          ...(it.is_tax_overridden ? { gst_rate: it.gst_rate } : {}),
        })),
      };

      if (useNewCustomer) {
        payload.new_customer = {
          name: newCustomerName,
          mobile: newCustomerMobile,
          gstin: newCustomerGstin,
          state: "Maharashtra",
          state_code: "27",
          customer_type: newCustomerGstin ? "BUSINESS" : "INDIVIDUAL",
        };
      } else {
        payload.customer = Number(customerId);
      }

      const draft = await apiFetch<Invoice>("/invoices/", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      if (issueImmediately) {
        await apiFetch<Invoice>(`/invoices/${draft.id}/issue/`, { method: "POST" });
      }
      navigate(`/invoices/${draft.id}`);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSaving(false);
    }
  };

  const itcWarnings = Array.from(
    new Set(
      (calcResult?.lines || [])
        .map((l) => l.itc_warning_message)
        .filter((msg) => Boolean(msg))
    )
  );

  const grandTotalNum = Number(calcResult?.summary?.grand_total || 0);
  const balanceDue = Math.max(0, grandTotalNum - (Number(advanceReceived) || 0));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Reception Billing Workspace"
        subtitle="Create GST-compliant invoices with live backend tax calculation."
        actions={
          <div className="hidden md:flex items-center gap-2 text-xs text-[var(--text-secondary)] bg-[var(--bg-surface)] border border-[var(--border-subtle)] rounded-[var(--radius-pill)] px-4 py-2">
            <Keyboard className="h-3.5 w-3.5 text-[var(--accent-primary)]" />
            <span>
              <kbd className="font-semibold text-[var(--text-primary)]">F2</kbd> Search
            </span>
            <span>&bull;</span>
            <span>
              <kbd className="font-semibold text-[var(--text-primary)]">Ctrl+S</kbd> Draft
            </span>
            <span>&bull;</span>
            <span>
              <kbd className="font-semibold text-[var(--text-primary)]">Ctrl+Enter</kbd> Issue
            </span>
          </div>
        }
      />

      <BookingPicker />

      {linkedBooking && (
        <div className="ds-card border-[var(--accent-primary)]/40 bg-[var(--accent-soft)]/40 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-start gap-3">
            <CalendarCheck className="h-5 w-5 text-[var(--accent-primary)] shrink-0 mt-0.5" />
            <div className="text-xs space-y-0.5">
              <p className="font-semibold text-sm text-[var(--text-primary)]">
                Billing for Booking {linkedBooking.booking_reference} ({linkedBooking.customer_name})
              </p>
              <p className="text-[var(--text-secondary)]">
                Guests: {linkedBooking.guest_count} &bull;{" "}
                {new Date(linkedBooking.start_datetime).toLocaleDateString()} to{" "}
                {new Date(linkedBooking.end_datetime).toLocaleDateString()} &bull; Agreed: ₹
                {linkedBooking.agreed_value} &bull; Advance Paid: ₹{linkedBooking.advance_received}
              </p>
            </div>
          </div>
          {linkedBooking.linked_invoices?.some((inv) => inv.status !== "CANCELLED") && !isPartialBilling && (
            <Link
              to={`/invoices/${
                linkedBooking.linked_invoices.find((inv) => inv.status !== "CANCELLED")!.id
              }`}
            >
              <SecondaryButton size="sm">View Existing Invoice</SecondaryButton>
            </Link>
          )}
        </div>
      )}

      {error && (
        <div className="ds-card border-red-200 bg-red-50/70 p-4 text-sm text-red-700">
          {error}
        </div>
      )}

      {itcWarnings.length > 0 && (
        <div className="ds-card border-[var(--accent-primary)]/30 bg-[var(--accent-soft)]/50 p-4 flex items-start gap-2.5 text-xs text-[var(--text-primary)]">
          <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5 text-[var(--accent-primary)]" />
          <div className="space-y-1">
            {itcWarnings.map((w, i) => (
              <p key={i}>{w}</p>
            ))}
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          {/* Section 1: Customer Details */}
          <FormSection
            stepNumber={1}
            title="Customer Details"
            description="Select an existing guest or register a new billing customer."
            action={
              <SecondaryButton
                size="sm"
                onClick={() => setUseNewCustomer((v) => !v)}
              >
                {useNewCustomer ? "Select Existing Customer" : "+ New Customer"}
              </SecondaryButton>
            }
          >
            {useNewCustomer ? (
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                <input
                  type="text"
                  placeholder="Customer Name"
                  value={newCustomerName}
                  onChange={(e) => setNewCustomerName(e.target.value)}
                  className="ds-input"
                />
                <input
                  type="text"
                  placeholder="Mobile Number"
                  value={newCustomerMobile}
                  onChange={(e) => setNewCustomerMobile(e.target.value)}
                  className="ds-input"
                />
                <input
                  type="text"
                  placeholder="Customer GSTIN (Optional)"
                  value={newCustomerGstin}
                  onChange={(e) => setNewCustomerGstin(e.target.value.toUpperCase())}
                  className="ds-input"
                />
              </div>
            ) : (
              <select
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

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-1">
              <div>
                <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                  Invoice Date
                </label>
                <input
                  type="date"
                  value={invoiceDate}
                  onChange={(e) => setInvoiceDate(e.target.value)}
                  className="ds-input"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                  Place of Supply State Code
                </label>
                <input
                  type="text"
                  maxLength={2}
                  value={placeOfSupplyCode}
                  onChange={(e) => setPlaceOfSupplyCode(e.target.value)}
                  className="ds-input"
                />
              </div>
            </div>
          </FormSection>

          {/* Section 2: Service Selection */}
          <FormSection
            stepNumber={2}
            title="Service Selection"
            description="Tap a service category card to configure and add it to the invoice."
          >
            <ServiceCategoryCardGrid
              categories={categories?.results || []}
              selectedCategoryId={selectedCategory?.id || null}
              onSelectCategory={handleSelectCard}
              searchRef={serviceSearchRef}
              loading={categoriesLoading}
            />

            {selectedCategory && (
              <div className="rounded-[var(--radius-card)] border border-[var(--accent-primary)] bg-[var(--accent-soft)]/35 p-5 space-y-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-sm font-semibold text-[var(--text-primary)]">
                      Configure: {selectedCategory.name}
                    </p>
                    <p className="text-xs text-[var(--text-secondary)] mt-0.5">
                      {draftSacCode || selectedCategory.gst_summary
                        ? `SAC ${draftSacCode || selectedCategory.gst_summary?.sac_code || "—"} • GST ${draftGstRate}%`
                        : "Configurable GST rule (calculated by backend)"}
                    </p>
                  </div>
                  <SecondaryButton size="sm" onClick={() => setSelectedCategory(null)}>
                    Close
                  </SecondaryButton>
                </div>

                {(services?.results || []).some((s) => s.category === selectedCategory.id) && (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <select
                      value={draftServiceId}
                      onChange={(e) => handleDraftServiceChange(e.target.value)}
                      className="ds-input"
                    >
                      <option value="">-- Select Service --</option>
                      {(services?.results || [])
                        .filter((s) => s.category === selectedCategory.id)
                        .map((s) => (
                          <option key={s.id} value={s.id}>
                            {s.code} — {s.name} (₹{s.base_price})
                          </option>
                        ))}
                    </select>
                    <input
                      type="text"
                      value={draftItemCode}
                      onChange={(e) => setDraftItemCode(e.target.value)}
                      placeholder="Item / SAC Code"
                      className="ds-input font-mono text-xs"
                    />
                  </div>
                )}

                <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
                  <input
                    type="text"
                    value={draftDesc}
                    onChange={(e) => setDraftDesc(e.target.value)}
                    placeholder="Description"
                    className="ds-input"
                  />
                  <input
                    type="number"
                    step="0.01"
                    min="0.01"
                    value={draftQty}
                    onChange={(e) => setDraftQty(e.target.value)}
                    placeholder="Qty"
                    className="ds-input"
                  />
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    value={draftPrice}
                    onChange={(e) => setDraftPrice(e.target.value)}
                    placeholder="Unit Price (₹)"
                    className="ds-input"
                  />
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    value={draftDiscount}
                    onChange={(e) => setDraftDiscount(e.target.value)}
                    placeholder="Discount (₹)"
                    className="ds-input"
                  />
                </div>

                <PrimaryButton size="sm" onClick={handleAddSelectedCategory}>
                  <Plus className="h-3.5 w-3.5" /> Add to Invoice
                </PrimaryButton>
              </div>
            )}
          </FormSection>

          {/* Section 3: Service Details & Line Items */}
          <FormSection
            stepNumber={3}
            title="Service Details & Line Items"
            description="Review line items, quantities, discounts, and GST overrides."
            action={
              <SecondaryButton size="sm" onClick={addEmptyRow}>
                <Plus className="h-3.5 w-3.5" /> Add Custom Line
              </SecondaryButton>
            }
          >
            <datalist id="billing-item-codes">
              {(services?.results || []).map((s) => (
                <option key={`svc-${s.id}`} value={s.code}>
                  {s.name} (₹{s.base_price}, GST {s.default_gst_rate || "0"}%)
                </option>
              ))}
              {Array.from(
                new Set(
                  (services?.results || [])
                    .map((s) => s.sac_code)
                    .filter((sac): sac is string => Boolean(sac))
                )
              ).map((sac) => (
                <option key={`sac-${sac}`} value={sac}>
                  SAC {sac}
                </option>
              ))}
            </datalist>
            <div className="space-y-3">
              {items.map((it, idx) => {
                const lineCalc = calcResult?.lines?.[idx];
                return (
                  <div
                    key={idx}
                    className="space-y-3 bg-[var(--bg-canvas)]/60 p-4 rounded-2xl border border-[var(--border-subtle)]"
                  >
                    <div className="grid grid-cols-1 md:grid-cols-12 gap-2.5 items-center">
                      <input
                        type="text"
                        list="billing-item-codes"
                        placeholder="Item / SAC Code"
                        value={it.item_code || it.sac_code || ""}
                        onChange={(e) => handleRowItemCodeChange(idx, e.target.value)}
                        className="md:col-span-2 ds-input py-1.5 text-xs font-mono"
                      />
                      <select
                        value={it.service || ""}
                        onChange={(e) =>
                          handleRowServiceChange(
                            idx,
                            e.target.value ? Number(e.target.value) : null
                          )
                        }
                        className="md:col-span-3 ds-input py-1.5 text-xs"
                      >
                        <option value="">-- Select Service --</option>
                        {(services?.results || []).map((s) => (
                          <option key={s.id} value={s.id}>
                            {s.name} (₹{s.base_price})
                          </option>
                        ))}
                      </select>
                      <select
                        value={it.service_category || ""}
                        onChange={(e) =>
                          handleRowCategoryChange(
                            idx,
                            e.target.value ? Number(e.target.value) : null
                          )
                        }
                        className="md:col-span-2 ds-input py-1.5 text-xs"
                      >
                        <option value="">-- GST Category --</option>
                        {categories?.results.map((cat) => (
                          <option key={cat.id} value={cat.id}>
                            {cat.name}
                          </option>
                        ))}
                      </select>
                      <input
                        type="text"
                        placeholder="Service Description"
                        value={it.description}
                        onChange={(e) => updateRow(idx, { description: e.target.value })}
                        className="md:col-span-2 ds-input py-1.5 text-xs"
                      />
                      <input
                        type="number"
                        step="0.01"
                        placeholder="Qty"
                        value={it.quantity}
                        onChange={(e) => updateRow(idx, { quantity: e.target.value })}
                        className="md:col-span-1 ds-input py-1.5 text-xs"
                      />
                      <input
                        type="number"
                        step="0.01"
                        placeholder="Rate"
                        value={it.unit_price}
                        onChange={(e) => updateRow(idx, { unit_price: e.target.value })}
                        className="md:col-span-1 ds-input py-1.5 text-xs"
                      />
                      <button
                        type="button"
                        onClick={() => removeRow(idx)}
                        title="Remove line"
                        className="md:col-span-1 h-8 rounded-full text-red-600 hover:bg-red-50 flex items-center justify-center transition"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>

                    <div className="flex flex-wrap items-center justify-between text-xs text-[var(--text-secondary)] gap-2 pt-1">
                      <div>
                        Taxable:{" "}
                        <strong className="text-[var(--text-primary)]">
                          ₹{lineCalc?.taxable_value || "0.00"}
                        </strong>{" "}
                        &bull; GST:{" "}
                        <strong className="text-[var(--text-primary)]">
                          {lineCalc?.gst_rate || "0.00"}%
                        </strong>{" "}
                        &bull; CGST: ₹{lineCalc?.cgst_amount || "0.00"} &bull; SGST: ₹
                        {lineCalc?.sgst_amount || "0.00"} &bull; IGST: ₹
                        {lineCalc?.igst_amount || "0.00"} &bull; Total:{" "}
                        <strong className="text-[var(--accent-primary)]">
                          ₹{lineCalc?.line_total || "0.00"}
                        </strong>
                      </div>
                      <div className="flex items-center gap-3">
                        <label className="inline-flex items-center gap-1.5">
                          <span>Disc ₹</span>
                          <input
                            type="number"
                            step="0.01"
                            min="0"
                            value={it.discount_amount}
                            onChange={(e) => updateRow(idx, { discount_amount: e.target.value })}
                            className="w-20 ds-input py-1 px-2 text-xs"
                          />
                        </label>
                        <label className="inline-flex items-center gap-1.5 cursor-pointer">
                          <input
                            type="checkbox"
                            checked={Boolean(it.is_tax_overridden)}
                            onChange={(e) =>
                              updateRow(idx, { is_tax_overridden: e.target.checked })
                            }
                            className="rounded accent-[var(--accent-primary)]"
                          />
                          <span>Override Tax (Auth)</span>
                        </label>
                      </div>
                    </div>
                    {lineCalc?.gst_rule_missing && <p role="alert" className="text-sm text-amber-700">No approved GST rule applies. Select a configured service or ask an administrator to review the GST master before billing.</p>}

                    <label className="field-label">
                      Supply classification reason (conditional packages only)
                      <input className="ds-input" maxLength={255} value={it.supply_confirmation_reason || ""}
                        onChange={e => updateRow(idx, { supply_confirmation_reason: e.target.value })}
                        placeholder="Manager’s reviewed classification and basis" />
                    </label>
                    {it.is_tax_overridden && (
                      <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5 pt-1">
                        <input
                          type="number"
                          step="0.01"
                          placeholder="Override GST %"
                          value={it.gst_rate}
                          onChange={(e) => updateRow(idx, { gst_rate: e.target.value })}
                          className="ds-input py-1.5 text-xs border-[var(--accent-primary)]"
                        />
                        <input
                          type="text"
                          placeholder="Mandatory override reason..."
                          value={it.tax_override_reason || ""}
                          onChange={(e) =>
                            updateRow(idx, { tax_override_reason: e.target.value })
                          }
                          className="md:col-span-2 ds-input py-1.5 text-xs border-[var(--accent-primary)]"
                        />
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </FormSection>

          {/* Section 4: GST Breakdown & Notes */}
          <FormSection
            stepNumber={4}
            title="GST Breakdown & Invoice Notes"
            description="Additional remarks printed on the tax invoice."
          >
            <textarea
              rows={2}
              placeholder="Invoice notes, payment instructions, or booking remarks..."
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="ds-input"
            />
          </FormSection>
        </div>

        {/* Section 5: Invoice Summary */}
        <InvoiceSummary
          taxableAmount={calcResult?.summary?.taxable_amount || "0.00"}
          cgstAmount={calcResult?.summary?.cgst_amount || "0.00"}
          sgstAmount={calcResult?.summary?.sgst_amount || "0.00"}
          igstAmount={calcResult?.summary?.igst_amount || "0.00"}
          grandTotal={calcResult?.summary?.grand_total || "0.00"}
          advanceReceived={advanceReceived}
          onAdvanceChange={setAdvanceReceived}
          balanceDue={balanceDue}
          saving={saving}
          onIssue={() => submitInvoice(true)}
          onSaveDraft={() => submitInvoice(false)}
        />
      </div>
    </div>
  );
}

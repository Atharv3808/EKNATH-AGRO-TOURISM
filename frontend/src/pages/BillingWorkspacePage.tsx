import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { AlertTriangle, CalendarCheck, Keyboard, Plus, Trash2, UserPlus } from "lucide-react";
import { BookingBilling, BookingPicker } from "../components/BookingBilling";
import { ServiceCategoryCardGrid } from "../components/ServiceCategoryCardGrid";
import { SearchableSelect } from "../components/SearchableSelect";
import { QuickAddCustomerModal } from "../components/QuickAddCustomerModal";
import { QuickAddItemModal } from "../components/QuickAddItemModal";
import { gstStates } from "../lib/gstStates";
import { InvoiceSummary } from "../components/InvoiceSummary";
import { useAuth } from "../context/AuthContext";
import { FormSection, PageHeader, PrimaryButton, SecondaryButton } from "../components/ui";
import {
  apiFetch,
  type Booking,
  type Customer,
  type Invoice,
  type InvoiceItem,
  type Service,
  type ServiceCategoryRecord,
} from "../lib/api";
import { fetchAllPages } from "../lib/pagination";
import { todayIST } from "../lib/date";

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
    cgst_rate?: string;
    sgst_rate?: string;
    igst_rate?: string;
    gst_rule_missing?: boolean;
    requires_supply_confirmation?: boolean;
  }[];
  summary: {
    taxable_amount: string;
    cgst_amount: string;
    sgst_amount: string;
    igst_amount: string;
    total_tax: string;
    round_off_amount?: string;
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
  const { i18n } = useTranslation();
  const { user } = useAuth();
  const canOverrideTax = ["SUPER_ADMIN", "ADMIN", "MANAGER"].includes(user?.role_code || "");
  const [searchParams] = useSearchParams();
  const bookingIdParam = searchParams.get("booking");
  const isPartialBilling = searchParams.get("partial") === "1";
  const serviceSearchRef = useRef<HTMLInputElement>(null);
  const [prefilledBookingId, setPrefilledBookingId] = useState<number | null>(null);

  const [customerId, setCustomerId] = useState("");
  const [showAddCustomer, setShowAddCustomer] = useState(false);
  const [addedCustomers, setAddedCustomers] = useState<Customer[]>([]);
  const [addItemRowIdx, setAddItemRowIdx] = useState<number | null>(null);
  const [addedServices, setAddedServices] = useState<Service[]>([]);
  const [invoiceLang, setInvoiceLang] = useState<"en" | "mr">(i18n.language === "mr" ? "mr" : "en");

  const [invoiceDate, setInvoiceDate] = useState(todayIST);
  const [placeOfSupplyCode, setPlaceOfSupplyCode] = useState("");
  const [advanceReceived, setAdvanceReceived] = useState("0.00");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [calcResult, setCalcResult] = useState<BackendCalcResponse | null>(null);
  const [previewError, setPreviewError] = useState("");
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
      is_tax_inclusive: true,
      is_tax_overridden: false,
      tax_override_reason: "",
    },
  ]);

  const { data: customersList } = useQuery({
    queryKey: ["customers-billing"],
    queryFn: () => fetchAllPages<Customer>("/customers/?is_active=true"),
  });

  const { data: categoriesList, isLoading: categoriesLoading } = useQuery({
    queryKey: ["gst-categories-billing"],
    queryFn: () => fetchAllPages<ServiceCategoryRecord>("/gst/categories/?is_active=true"),
  });

  const { data: servicesList } = useQuery({
    queryKey: ["services-billing"],
    queryFn: () => fetchAllPages<Service>("/services/?is_active=true"),
  });

  const mergedCustomers = useMemo(() => {
    const map = new Map<number, Customer>();
    (customersList || []).forEach((c) => map.set(c.id, c));
    addedCustomers.forEach((c) => map.set(c.id, c));
    return Array.from(map.values());
  }, [customersList, addedCustomers]);

  const mergedServices = useMemo(() => {
    const map = new Map<number, Service>();
    (servicesList || []).forEach((s) => map.set(s.id, s));
    addedServices.forEach((s) => map.set(s.id, s));
    return Array.from(map.values());
  }, [servicesList, addedServices]);

  const customers = customersList || addedCustomers.length ? { results: mergedCustomers } : undefined;
  const categories = categoriesList ? { results: categoriesList } : undefined;
  const services = servicesList || addedServices.length ? { results: mergedServices } : undefined;

  const customerOptions = useMemo(
    () =>
      mergedCustomers.map((c) => ({
        value: String(c.id),
        label: c.name,
        sublabel: [c.mobile, c.alternate_mobile, c.city].filter(Boolean).join(" · "),
        keywords: `${c.name} ${c.mobile} ${c.alternate_mobile || ""} ${c.gstin || ""} ${c.email || ""}`,
      })),
    [mergedCustomers]
  );

  const serviceOptions = useMemo(
    () =>
      mergedServices.map((s) => ({
        value: String(s.id),
        label: s.name,
        sublabel: `₹${s.base_price} · GST ${s.gst_summary?.gst_rate ?? s.default_gst_rate ?? "0"}% · ${s.code}`,
        keywords: `${s.name} ${s.name_mr || ""} ${s.code} ${s.sac_code || ""} ${s.category_name || ""}`,
      })),
    [mergedServices]
  );

  const { data: linkedBooking } = useQuery({
    queryKey: ["booking-for-billing", bookingIdParam],
    queryFn: () => apiFetch<Booking>(`/bookings/${bookingIdParam}/`),
    enabled: Boolean(bookingIdParam),
  });

  useEffect(() => {
    if (!linkedBooking || prefilledBookingId === linkedBooking.id) return;
    setPrefilledBookingId(linkedBooking.id);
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
          is_tax_inclusive: true,
          is_tax_overridden: false,
          tax_override_reason: "",
        }))
      );
    }
  }, [linkedBooking, prefilledBookingId]);

  const selectedCustomer = customers?.results.find((c) => String(c.id) === customerId);

  // Authoritative backend GST calculation preview
  useEffect(() => {
    let active = true;
    setCalcResult(null);
    setPreviewError("");
    const timer = setTimeout(async () => {
      try {
        const res = await apiFetch<BackendCalcResponse>("/gst/calculate/", {
          method: "POST",
          body: JSON.stringify({
            customer_state_code: selectedCustomer?.state_code || "27",
            customer_gstin: selectedCustomer?.gstin || "",
            explicit_place_of_supply: placeOfSupplyCode || undefined,
            invoice_date: invoiceDate,
            items: items.map((it) => ({
              service: it.service || null,
              service_category: it.service_category || null,
              sac_code: it.sac_code || "",
              quantity: it.quantity || "1.00",
              unit_price: it.unit_price || "0.00",
              discount_amount: it.discount_amount || "0.00",
              is_tax_inclusive: true,
              is_tax_overridden: Boolean(it.is_tax_overridden),
              ...(it.is_tax_overridden ? { gst_rate: it.gst_rate || "0.00" } : {}),
            })),
          }),
        });
        if (active) setCalcResult(res);
      } catch (err) {
        if (active) setPreviewError((err as Error).message);
      }
    }, 200);
    return () => { active = false; clearTimeout(timer); };
  }, [items, placeOfSupplyCode, invoiceDate, customerId, selectedCustomer]);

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
        is_tax_inclusive: true,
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
    setDraftSacCode(firstSvc?.gst_summary?.sac_code || firstSvc?.sac_code || cat.gst_summary?.sac_code || "");
    setDraftGstRate(firstSvc?.gst_summary?.gst_rate || cat.gst_summary?.gst_rate || "0.00");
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
    setDraftSacCode(svc.gst_summary?.sac_code || svc.sac_code || selectedCategory?.gst_summary?.sac_code || "");
    setDraftGstRate(svc.gst_summary?.gst_rate || selectedCategory?.gst_summary?.gst_rate || "0.00");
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
        is_tax_inclusive: true,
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
      sac_code: svc.gst_summary?.sac_code || svc.sac_code || cat?.gst_summary?.sac_code || "",
      description: svc.name,
      unit_price: svc.base_price || "0.00",
      gst_rate: svc.gst_summary?.gst_rate || cat?.gst_summary?.gst_rate || "0.00",
    });
  };

  const handleRowCategoryChange = (idx: number, catId: number | null) => {
    if (!catId) {
      updateRow(idx, { service_category: null, service: null });
      return;
    }
    const cat = (categories?.results || []).find((c) => c.id === catId);
    const firstSvc = (services?.results || []).find((s) => s.category === catId);
    const current = items[idx];
    const currentSvc = (services?.results || []).find((s) => s.id === current?.service);
    const keepCurrentService = Boolean(currentSvc && currentSvc.category === catId);
    updateRow(idx, {
      service_category: catId,
      ...(firstSvc && !keepCurrentService
        ? {
            service: firstSvc.id,
            item_code: firstSvc.code,
            description: current?.description || firstSvc.name,
            unit_price: Number(current?.unit_price) > 0 ? current.unit_price : firstSvc.base_price,
            sac_code: firstSvc.gst_summary?.sac_code || firstSvc.sac_code || cat?.gst_summary?.sac_code || "",
            gst_rate: firstSvc.gst_summary?.gst_rate || cat?.gst_summary?.gst_rate || "0.00",
          }
        : {
            service: keepCurrentService ? current?.service ?? null : null,
            sac_code: cat?.gst_summary?.sac_code || current?.sac_code || "",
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
        sac_code: matchedService.gst_summary?.sac_code || matchedService.sac_code || cat?.gst_summary?.sac_code || "",
        unit_price: matchedService.base_price || "0.00",
        gst_rate: matchedService.gst_summary?.gst_rate || cat?.gst_summary?.gst_rate || "0.00",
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
        sac_code: matchedBySac.gst_summary?.sac_code || matchedBySac.sac_code || normalized,
        gst_rate: matchedBySac.gst_summary?.gst_rate || "0.00",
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
    if (!customerId) {
      setError("Please select a customer or click + Add Customer.");
      return;
    }
    if (
      !calcResult ||
      !Array.isArray(calcResult.lines) ||
      calcResult.lines.some((line, index) => line.gst_rule_missing && !items[index]?.is_tax_overridden)
    ) {
      setError(previewError || "Wait for a valid GST calculation and resolve any missing GST rules before saving.");
      return;
    }
    setError("");
    setSaving(true);
    try {
      const payload: Record<string, unknown> = {
        customer: Number(customerId),
        invoice_date: invoiceDate,
        ...(placeOfSupplyCode ? { place_of_supply_state_code: placeOfSupplyCode } : {}),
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
          is_tax_inclusive: true,
          is_tax_overridden: Boolean(it.is_tax_overridden),
          tax_override_reason: it.tax_override_reason || "",
          supply_confirmation_reason: it.supply_confirmation_reason || "",
          ...(it.is_tax_overridden ? { gst_rate: it.gst_rate } : {}),
        })),
      };

      const draft = await apiFetch<Invoice>("/invoices/", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      if (issueImmediately) {
        await apiFetch<Invoice>(`/invoices/${draft.id}/issue/`, { method: "POST" });
      }
      navigate(`/invoices/${draft.id}?lang=${invoiceLang}${issueImmediately ? "&created=1" : ""}`);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSaving(false);
    }
  };

  const itcWarnings = Array.from(
    new Set(
      (calcResult?.lines || [])
        .filter((_, idx) => {
          const it = items[idx];
          return Boolean(
            it &&
              (it.service_category ||
                it.service ||
                it.sac_code ||
                it.description.trim() ||
                Number(it.unit_price) > 0)
          );
        })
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

      {previewError && (
        <div role="alert" className="ds-card border-red-200 bg-red-50/70 p-4 text-sm text-red-700">
          {previewError}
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
            description="Search an existing guest or add a new billing customer permanently."
            action={
              <SecondaryButton size="sm" onClick={() => setShowAddCustomer(true)}>
                <UserPlus className="h-3.5 w-3.5" /> + Add Customer
              </SecondaryButton>
            }
          >
            <div className="space-y-1.5">
              <SearchableSelect
                options={customerOptions}
                value={customerId}
                onChange={setCustomerId}
                placeholder="-- Search or Select Customer --"
                searchPlaceholder="Search by name, mobile, or GSTIN..."
                emptyText="No customer found. Click + Add Customer above."
                ariaLabel="Search Customer"
              />
              {selectedCustomer && (
                <p className="text-xs text-[var(--text-secondary)]">
                  Selected: <strong className="text-[var(--text-primary)]">{selectedCustomer.name}</strong> · {selectedCustomer.mobile}
                  {selectedCustomer.alternate_mobile ? ` / ${selectedCustomer.alternate_mobile}` : ""}
                  {selectedCustomer.gstin ? ` · GSTIN ${selectedCustomer.gstin}` : ""}
                  {selectedCustomer.address ? ` · ${selectedCustomer.address}` : ""}
                </p>
              )}
            </div>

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
                  Place of Supply
                </label>
                <select aria-label="Place of Supply" value={placeOfSupplyCode}
                  onChange={(e) => setPlaceOfSupplyCode(e.target.value)} className="ds-input">
                  <option value="">Automatic from GST rule</option>
                  {Object.entries(gstStates).map(([code, name]) => <option key={code} value={code}>{name} ({code})</option>)}
                </select>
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
                    placeholder="Unit Price (Incl. GST ₹)"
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
            description="Configured prices are GST-inclusive. Tax is extracted automatically by the backend."
            action={
              <div className="flex flex-wrap items-center gap-2">
                {canOverrideTax && (
                  <SecondaryButton size="sm" onClick={() => setAddItemRowIdx(items.length - 1)}>
                    <Plus className="h-3.5 w-3.5" /> + Add Item
                  </SecondaryButton>
                )}
                <SecondaryButton size="sm" onClick={addEmptyRow}>
                  <Plus className="h-3.5 w-3.5" /> Add Item Row
                </SecondaryButton>
              </div>
            }
          >
            <datalist id="billing-item-codes">
              {(services?.results || []).map((s) => (
                <option key={`svc-${s.id}`} value={s.code}>
                  {s.name} (₹{s.base_price}, GST {s.gst_summary?.gst_rate ?? s.default_gst_rate ?? "0"}%)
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
                      <div className="md:col-span-3">
                        <SearchableSelect
                          options={serviceOptions}
                          value={it.service ? String(it.service) : ""}
                          onChange={(val) => handleRowServiceChange(idx, val ? Number(val) : null)}
                          placeholder="-- Search Item --"
                          searchPlaceholder="Search item, Marathi name, code..."
                          emptyText={canOverrideTax ? "Not found. Click + Add Item above." : "No item found."}
                          ariaLabel={`Search item for row ${idx + 1}`}
                        />
                      </div>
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
                      <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                        <span className="inline-flex items-center rounded-full bg-[var(--accent-soft)] text-[var(--accent-primary)] px-2 py-0.5 text-[10px] font-semibold">
                          GST Inclusive
                        </span>
                        <span>
                          Taxable:{" "}
                          <strong className="text-[var(--text-primary)]">
                            ₹{lineCalc?.taxable_value || "0.00"}
                          </strong>
                        </span>
                        <span>&bull;</span>
                        <span>
                          GST:{" "}
                          <strong className="text-[var(--text-primary)]">
                            {lineCalc?.gst_rule_missing && !it.is_tax_overridden
                              ? "Pending"
                              : `${lineCalc?.gst_rate || "0.00"}%`}
                          </strong>
                        </span>
                        <span>&bull;</span>
                        <span>CGST: ₹{lineCalc?.cgst_amount || "0.00"}</span>
                        <span>&bull;</span>
                        <span>SGST: ₹{lineCalc?.sgst_amount || "0.00"}</span>
                        {Number(lineCalc?.igst_amount || 0) > 0 && (
                          <>
                            <span>&bull;</span>
                            <span>IGST: ₹{lineCalc?.igst_amount || "0.00"}</span>
                          </>
                        )}
                        <span>&bull;</span>
                        <span>
                          Final:{" "}
                          <strong className="text-[var(--accent-primary)]">
                            ₹{lineCalc?.line_total || "0.00"}
                          </strong>
                        </span>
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
                        {canOverrideTax && (
                          <label className="inline-flex items-center gap-1.5 cursor-pointer">
                            <input
                              type="checkbox"
                              checked={Boolean(it.is_tax_overridden)}
                              onChange={(e) =>
                                updateRow(idx, { is_tax_overridden: e.target.checked })
                              }
                              className="rounded accent-[var(--accent-primary)]"
                            />
                            <span>Override Tax (Admin)</span>
                          </label>
                        )}
                      </div>
                    </div>
                    {lineCalc?.gst_rule_missing && (it.service_category || it.service || it.sac_code || it.description.trim()) && <p role="alert" className="text-sm text-amber-700">No approved GST rule applies. Select a configured service or ask an administrator to review the GST master before billing.</p>}

                    {lineCalc?.requires_supply_confirmation && (
                      <label className="field-label">
                        Supply classification reason (required for this package)
                        <input className="ds-input" maxLength={255} value={it.supply_confirmation_reason || ""}
                          onChange={e => updateRow(idx, { supply_confirmation_reason: e.target.value })}
                          placeholder="Manager’s reviewed classification and basis" />
                      </label>
                    )}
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
          roundOff={calcResult?.summary?.round_off_amount}
          gstReady={Boolean(
            calcResult &&
              Array.isArray(calcResult.lines) &&
              calcResult.lines.every((line, index) => !line.gst_rule_missing || items[index]?.is_tax_overridden)
          )}
          advanceReceived={advanceReceived}
          onAdvanceChange={setAdvanceReceived}
          balanceDue={balanceDue}
          saving={saving}
          invoiceLang={invoiceLang}
          onInvoiceLangChange={setInvoiceLang}
          onIssue={() => submitInvoice(true)}
          onSaveDraft={() => submitInvoice(false)}
        />
      </div>

      <QuickAddCustomerModal
        open={showAddCustomer}
        onClose={() => setShowAddCustomer(false)}
        onCreated={(cust) => {
          setAddedCustomers((prev) => [cust, ...prev.filter((c) => c.id !== cust.id)]);
          setCustomerId(String(cust.id));
        }}
      />

      <QuickAddItemModal
        open={addItemRowIdx !== null}
        onClose={() => setAddItemRowIdx(null)}
        onCreated={(svc) => {
          setAddedServices((prev) => [svc, ...prev.filter((s) => s.id !== svc.id)]);
          const targetIdx = addItemRowIdx;
          const cat = (categories?.results || []).find((c) => c.id === svc.category);
          if (targetIdx !== null && targetIdx >= 0 && targetIdx < items.length) {
            updateRow(targetIdx, {
              service: svc.id,
              service_category: svc.category ?? null,
              item_code: svc.code,
              sac_code: svc.gst_summary?.sac_code || svc.sac_code || cat?.gst_summary?.sac_code || "",
              description: svc.name,
              unit_price: svc.base_price || "0.00",
              gst_rate: svc.gst_summary?.gst_rate || cat?.gst_summary?.gst_rate || "0.00",
            });
          } else {
            setItems((prev) => [
              ...prev,
              {
                service: svc.id,
                service_category: svc.category ?? null,
                item_code: svc.code,
                sac_code: svc.gst_summary?.sac_code || svc.sac_code || cat?.gst_summary?.sac_code || "",
                description: svc.name,
                quantity: "1.00",
                unit_price: svc.base_price || "0.00",
                discount_amount: "0.00",
                gst_rate: svc.gst_summary?.gst_rate || cat?.gst_summary?.gst_rate || "0.00",
                is_tax_inclusive: true,
                is_tax_overridden: false,
                tax_override_reason: "",
              },
            ]);
          }
          setAddItemRowIdx(null);
        }}
      />
    </div>
  );
}

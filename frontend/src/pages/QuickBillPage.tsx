import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import {
  ArrowLeft,
  BedDouble,
  Building2,
  Car,
  CheckCircle2,
  Coffee,
  Droplet,
  Flame,
  Lock,
  Minus,
  Plus,
  Sparkles,
  Sun,
  Trash2,
  Trees,
  UtensilsCrossed,
  Waves,
  Tent,
  Shirt,
  Speaker,
  Zap,
  Camera,
  Users,
  Armchair,
  Snowflake,
  Cake,
  CupSoda,
  UserPlus,
} from "lucide-react";
import {
  apiFetch,
  type Customer,
  type Invoice,
  type Service,
  type ServiceCategoryRecord,
} from "../lib/api";
import { fetchAllPages } from "../lib/pagination";
import { todayIST } from "../lib/date";
import { PrimaryButton, SecondaryButton } from "../components/ui";
import { SearchableSelect } from "../components/SearchableSelect";
import { QuickAddCustomerModal } from "../components/QuickAddCustomerModal";
import { QuickAddItemModal } from "../components/QuickAddItemModal";
import { useAuth } from "../context/AuthContext";

const CATEGORY_ORDER = [
  "COTTAGE_UPTO_7500",
  "TENT_ACCOM",
  "DAY_PICNIC",
  "RESTAURANT_FOOD",
  "HALL_BOOKING",
  "LAWN_BOOKING",
  "EVENT_MANAGEMENT",
  "OTHER_ACTIVITIES",
];

function getIcon(key?: string) {
  switch (key) {
    case "COTTAGE_UPTO_7500":
    case "COTTAGE_ABOVE_7500":
    case "bed":
    case "mattress":
      return BedDouble;
    case "TENT_ACCOM":
      return Tent;
    case "DAY_PICNIC":
      return Sun;
    case "RESTAURANT_FOOD":
    case "OUTDOOR_CATERING":
    case "utensils":
    case "soup":
    case "drumstick":
      return UtensilsCrossed;
    case "HALL_BOOKING":
    case "HALL_CATERING_PKG":
      return Building2;
    case "LAWN_BOOKING":
      return Trees;
    case "EVENT_MANAGEMENT":
    case "DECORATION_SERVICES":
      return Sparkles;
    case "flame":
      return Flame;
    case "waves":
      return Waves;
    case "car":
      return Car;
    case "shirt":
      return Shirt;
    case "coffee":
      return Coffee;
    case "droplet":
      return Droplet;
    case "ac":
      return Snowflake;
    case "armchair":
      return Armchair;
    case "speaker":
      return Speaker;
    case "zap":
      return Zap;
    case "camera":
      return Camera;
    case "users":
      return Users;
    case "cake":
      return Cake;
    case "cup":
      return CupSoda;
    default:
      return Plus;
  }
}

interface CartLine {
  service: Service;
  quantity: number;
}

interface CalcLine {
  taxable_value: string;
  gst_rate: string;
  cgst_amount: string;
  sgst_amount: string;
  igst_amount: string;
  total_tax: string;
  line_total: string;
  gst_rule_missing?: boolean;
}

interface CalcResponse {
  lines: CalcLine[];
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

export function QuickBillPage() {
  const { t, i18n } = useTranslation();
  const isMr = i18n.language === "mr";
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const canManageItems = ["SUPER_ADMIN", "ADMIN", "MANAGER"].includes(user?.role_code || "");

  const [selectedCategory, setSelectedCategory] = useState<ServiceCategoryRecord | null>(null);
  const [cart, setCart] = useState<CartLine[]>([]);
  const [customerId, setCustomerId] = useState("");
  const [showAddCustomer, setShowAddCustomer] = useState(false);
  const [addedCustomers, setAddedCustomers] = useState<Customer[]>([]);
  const [showAddItem, setShowAddItem] = useState(false);
  const [addedServices, setAddedServices] = useState<Service[]>([]);
  const [invoiceLang, setInvoiceLang] = useState<"en" | "mr">(isMr ? "mr" : "en");
  const [calc, setCalc] = useState<CalcResponse | null>(null);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  const { data: categories } = useQuery({
    queryKey: ["quick-bill-categories"],
    queryFn: () => fetchAllPages<ServiceCategoryRecord>("/gst/categories/?is_active=true"),
  });

  const { data: services } = useQuery({
    queryKey: ["quick-bill-services"],
    queryFn: () => fetchAllPages<Service>("/services/?is_active=true"),
  });

  const { data: customers } = useQuery({
    queryKey: ["quick-bill-customers"],
    queryFn: () => fetchAllPages<Customer>("/customers/?is_active=true"),
  });

  const primaryCategories = useMemo(() => {
    const all = categories || [];
    const ordered = CATEGORY_ORDER.map((code) => all.find((c) => c.code === code)).filter(Boolean) as ServiceCategoryRecord[];
    return ordered.length > 0 ? ordered : all.slice(0, 8);
  }, [categories]);

  const mergedCustomers = useMemo(() => {
    const map = new Map<number, Customer>();
    (customers || []).forEach((c) => map.set(c.id, c));
    addedCustomers.forEach((c) => map.set(c.id, c));
    return Array.from(map.values());
  }, [customers, addedCustomers]);

  const mergedServices = useMemo(() => {
    const map = new Map<number, Service>();
    (services || []).forEach((s) => map.set(s.id, s));
    addedServices.forEach((s) => map.set(s.id, s));
    return Array.from(map.values());
  }, [services, addedServices]);

  const customerOptions = useMemo(
    () =>
      mergedCustomers.map((c) => ({
        value: String(c.id),
        label: c.name,
        sublabel: [c.mobile, c.alternate_mobile, c.city].filter(Boolean).join(" · "),
        keywords: `${c.name} ${c.mobile} ${c.alternate_mobile || ""} ${c.gstin || ""}`,
      })),
    [mergedCustomers]
  );

  const subServices = useMemo(() => {
    if (!selectedCategory) return [];
    return mergedServices.filter((s) => {
      if (s.category === selectedCategory.id) return true;
      const parents = (s.parent_category_codes || "").split(",").map((p) => p.trim().toUpperCase());
      return parents.includes(selectedCategory.code.toUpperCase());
    });
  }, [selectedCategory, mergedServices]);

  const selectedCustomer = mergedCustomers.find((c) => String(c.id) === customerId);

  const addServiceToCart = (svc: Service) => {
    setCart((prev) => {
      const idx = prev.findIndex((c) => c.service.id === svc.id);
      if (idx >= 0) {
        return prev.map((c, i) => (i === idx ? { ...c, quantity: c.quantity + 1 } : c));
      }
      return [...prev, { service: svc, quantity: 1 }];
    });
  };

  const changeQty = (svcId: number, delta: number) => {
    setCart((prev) =>
      prev
        .map((c) => (c.service.id === svcId ? { ...c, quantity: c.quantity + delta } : c))
        .filter((c) => c.quantity > 0)
    );
  };

  const removeLine = (svcId: number) => {
    setCart((prev) => prev.filter((c) => c.service.id !== svcId));
  };

  const pickCategory = (cat: ServiceCategoryRecord) => {
    setSelectedCategory(cat);
    setError("");
    const mainSvc = (services || []).find((s) => s.category === cat.id && !s.is_addon);
    if (mainSvc) {
      setCart([{ service: mainSvc, quantity: 1 }]);
    } else {
      setCart([]);
    }
  };

  // Authoritative backend GST-inclusive calculation
  useEffect(() => {
    if (cart.length === 0) {
      setCalc(null);
      return;
    }
    let active = true;
    const timer = setTimeout(async () => {
      try {
        const res = await apiFetch<CalcResponse>("/gst/calculate/", {
          method: "POST",
          body: JSON.stringify({
            customer_state_code: selectedCustomer?.state_code || "27",
            customer_gstin: selectedCustomer?.gstin || "",
            invoice_date: todayIST(),
            items: cart.map((c) => ({
              service: c.service.id,
              service_category: c.service.category || null,
              sac_code: c.service.sac_code || "",
              quantity: String(c.quantity),
              unit_price: c.service.base_price,
              discount_amount: "0.00",
              is_tax_inclusive: true,
            })),
          }),
        });
        if (active) setCalc(res);
      } catch (err) {
        if (active) setError((err as Error).message);
      }
    }, 150);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [cart, selectedCustomer]);

  // Group GST breakdown strictly from backend-calculated lines
  const rateBuckets = useMemo(() => {
    const map = new Map<string, { taxable: number; tax: number; inclusive: number }>();
    (calc?.lines || []).forEach((l) => {
      if (l.gst_rule_missing) return;
      const key = Number(l.gst_rate).toFixed(0);
      const cur = map.get(key) || { taxable: 0, tax: 0, inclusive: 0 };
      cur.taxable += Number(l.taxable_value || 0);
      cur.tax += Number(l.total_tax || 0);
      cur.inclusive += Number(l.line_total || 0);
      map.set(key, cur);
    });
    return Array.from(map.entries()).sort((a, b) => Number(a[0]) - Number(b[0]));
  }, [calc]);

  const handleCreateBill = async () => {
    if (saving || cart.length === 0) return;
    if (!customerId) {
      setError(isMr ? "कृपया ग्राहक निवडा किंवा नवीन ग्राहक जोडा." : "Please select or add a customer.");
      return;
    }
    setSaving(true);
    setError("");
    try {
      const payload: Record<string, unknown> = {
        customer: Number(customerId),
        invoice_date: todayIST(),
        items: cart.map((c) => ({
          service: c.service.id,
          service_category: c.service.category || null,
          description: invoiceLang === "mr" && c.service.name_mr ? c.service.name_mr : c.service.name,
          item_code: c.service.code,
          sac_code: c.service.sac_code || "",
          quantity: String(c.quantity),
          unit_price: c.service.base_price,
          discount_amount: "0.00",
          is_tax_inclusive: true,
        })),
      };
      const draft = await apiFetch<Invoice>("/invoices/", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      await apiFetch<Invoice>(`/invoices/${draft.id}/issue/`, { method: "POST" });
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["invoices"] }),
        queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] }),
        queryClient.invalidateQueries({ queryKey: ["report-gst"] }),
      ]);
      navigate(`/invoices/${draft.id}?created=1&lang=${invoiceLang}`);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSaving(false);
    }
  };

  if (!selectedCategory) {
    return (
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold text-[var(--text-primary)]">{t("easy.pickCategory")}</h1>
            <p className="text-sm text-[var(--text-secondary)] mt-0.5">{t("easy.lockedRateHint")}</p>
          </div>
          <Link to="/easy">
            <SecondaryButton>
              <ArrowLeft className="h-4 w-4" /> {t("easy.backToHome")}
            </SecondaryButton>
          </Link>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {primaryCategories.map((cat) => {
            const Icon = getIcon(cat.code);
            return (
              <button
                key={cat.id}
                type="button"
                onClick={() => pickCategory(cat)}
                className="ds-card p-6 flex flex-col items-center justify-center text-center gap-3 hover:border-[var(--accent-primary)] hover:bg-[var(--accent-soft)]/35 active:scale-[0.98] transition min-h-[150px]"
              >
                <div className="h-14 w-14 rounded-2xl bg-[var(--accent-soft)] text-[var(--accent-primary)] flex items-center justify-center">
                  <Icon className="h-7 w-7" />
                </div>
                <div>
                  <p className="text-base font-bold text-[var(--text-primary)]">
                    {isMr && cat.name_mr ? cat.name_mr : cat.name}
                  </p>
                  {cat.gst_summary && (
                    <span className="inline-block mt-1 rounded-full bg-[var(--bg-canvas)] px-2.5 py-0.5 text-[11px] font-semibold text-[var(--text-secondary)]">
                      GST {cat.gst_summary.gst_rate}% ({t("common.gstInclusive")})
                    </span>
                  )}
                </div>
              </button>
            );
          })}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-4xl mx-auto">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <button
          type="button"
          onClick={() => setSelectedCategory(null)}
          className="inline-flex items-center gap-2 text-sm font-semibold text-[var(--accent-primary)] hover:underline"
        >
          <ArrowLeft className="h-4 w-4" /> {t("common.back")}
        </button>
        <div className="rounded-[var(--radius-pill)] bg-[var(--accent-primary)] text-white px-5 py-2 text-sm font-bold">
          {isMr && selectedCategory.name_mr ? selectedCategory.name_mr : selectedCategory.name}
        </div>
      </div>

      {error && (
        <div role="alert" className="ds-card border-red-200 bg-red-50/80 p-4 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* Customer Picker */}
      <section className="ds-card p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <label className="text-sm font-bold text-[var(--text-primary)]">{t("easy.selectCustomer")}</label>
          <SecondaryButton size="sm" onClick={() => setShowAddCustomer(true)}>
            <UserPlus className="h-3.5 w-3.5" /> + {t("easy.quickCustomer")}
          </SecondaryButton>
        </div>
        <SearchableSelect
          options={customerOptions}
          value={customerId}
          onChange={setCustomerId}
          placeholder={`-- ${t("easy.selectCustomer")} --`}
          searchPlaceholder={isMr ? "नाव किंवा मोबाईल नंबर शोधा..." : "Search by name or mobile..."}
          emptyText={isMr ? "ग्राहक सापडला नाही. वरून नवीन जोडा." : "No customer found. Add one above."}
          ariaLabel={t("easy.selectCustomer")}
        />
        {selectedCustomer && (
          <p className="text-xs text-[var(--text-secondary)]">
            {selectedCustomer.name} · {selectedCustomer.mobile}
            {selectedCustomer.alternate_mobile ? ` / ${selectedCustomer.alternate_mobile}` : ""}
          </p>
        )}
      </section>

      {/* Active Cart Lines (Screenshot Style with +/- Steppers & Locked Rates) */}
      <section className="ds-card p-5 space-y-4">
        <div className="flex items-center justify-between border-b border-[var(--border-subtle)] pb-2.5">
          <span className="text-sm font-bold text-[var(--text-primary)]">{t("easy.newBill")}</span>
          <span className="inline-flex items-center gap-1 text-xs font-semibold text-[var(--text-secondary)]">
            <Lock className="h-3.5 w-3.5" /> {t("common.rateLocked")} · {t("common.gstInclusive")}
          </span>
        </div>

        {cart.length === 0 ? (
          <p className="text-sm text-[var(--text-secondary)] py-4 text-center">{t("easy.emptyCart")}</p>
        ) : (
          <div className="divide-y divide-[var(--border-subtle)]">
            {cart.map((line, idx) => {
              const Icon = getIcon(line.service.icon_key || selectedCategory.code);
              const lineCalc = calc?.lines?.[idx];
              const lineTotal = lineCalc?.line_total || (Number(line.service.base_price) * line.quantity).toFixed(2);
              return (
                <div key={line.service.id} className="py-3 flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="h-10 w-10 rounded-xl bg-[var(--accent-soft)] text-[var(--accent-primary)] flex items-center justify-center shrink-0">
                      <Icon className="h-5 w-5" />
                    </div>
                    <div className="min-w-0">
                      <p className="font-bold text-sm text-[var(--text-primary)] truncate">
                        {isMr && line.service.name_mr ? line.service.name_mr : line.service.name}
                      </p>
                      <p className="text-xs text-[var(--text-secondary)]">
                        ₹{line.service.base_price} × {line.quantity}
                        {lineCalc && !lineCalc.gst_rule_missing ? ` · GST ${lineCalc.gst_rate}%` : ""}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      aria-label={`Decrease ${line.service.name}`}
                      onClick={() => changeQty(line.service.id, -1)}
                      className="h-9 w-9 rounded-full border border-[var(--border-subtle)] bg-[var(--bg-canvas)] flex items-center justify-center font-bold text-[var(--text-primary)] active:scale-95"
                    >
                      <Minus className="h-4 w-4" />
                    </button>
                    <span className="w-7 text-center font-bold text-sm">{line.quantity}</span>
                    <button
                      type="button"
                      aria-label={`Increase ${line.service.name}`}
                      onClick={() => changeQty(line.service.id, 1)}
                      className="h-9 w-9 rounded-full bg-[var(--accent-primary)] text-white flex items-center justify-center font-bold active:scale-95"
                    >
                      <Plus className="h-4 w-4" />
                    </button>
                    <span className="w-24 text-right font-bold text-sm text-[var(--text-primary)]">
                      ₹{Number(lineTotal).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                    </span>
                    <button
                      type="button"
                      aria-label={`Remove ${line.service.name}`}
                      onClick={() => removeLine(line.service.id)}
                      className="h-8 w-8 rounded-full text-red-600 hover:bg-red-50 flex items-center justify-center"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {/* Quick-Add Sub-Service Chips (matching uploaded screenshot!) */}
        <div className="pt-3 border-t border-[var(--border-subtle)] space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm font-bold text-[var(--accent-primary)] inline-flex items-center gap-1.5">
              <Plus className="h-4 w-4" /> {t("easy.addSubService")}
            </p>
            {canManageItems && (
              <SecondaryButton size="sm" onClick={() => setShowAddItem(true)}>
                <Plus className="h-3.5 w-3.5" /> + Add Item
              </SecondaryButton>
            )}
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-2.5">
            {subServices.map((svc) => {
              const Icon = getIcon(svc.icon_key || selectedCategory.code);
              return (
                <button
                  key={svc.id}
                  type="button"
                  onClick={() => addServiceToCart(svc)}
                  className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-canvas)]/70 hover:bg-[var(--accent-soft)] hover:border-[var(--accent-primary)] p-3 flex flex-col items-center text-center gap-1.5 active:scale-95 transition"
                >
                  <Icon className="h-5 w-5 text-[var(--accent-primary)]" />
                  <span className="text-xs font-bold text-[var(--text-primary)] leading-tight">
                    {isMr && svc.name_mr ? svc.name_mr : svc.name}
                  </span>
                  <span className="text-[11px] font-semibold text-[var(--text-secondary)]">
                    ₹{svc.base_price}
                  </span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Rate-Wise GST Summary & Final Total */}
        {calc && (
          <div className="pt-4 border-t border-[var(--border-subtle)] space-y-2.5">
            {rateBuckets.map(([rate, bucket]) => (
              <div key={rate} className="flex justify-between text-sm text-[var(--text-secondary)]">
                <span>
                  {t("easy.taxAt")} {rate}% (₹{bucket.taxable.toFixed(2)})
                </span>
                <span className="font-semibold text-[var(--text-primary)]">₹{bucket.tax.toFixed(2)}</span>
              </div>
            ))}
            <div className="rounded-2xl bg-[var(--accent-soft)]/70 border border-[var(--accent-primary)]/30 p-4 flex items-center justify-between gap-3">
              <div>
                <p className="text-xs font-semibold text-[var(--text-secondary)]">{t("easy.finalTotal")}</p>
                <p className="text-2xl font-bold text-[var(--accent-primary)]">
                  ₹{Number(calc.summary.grand_total).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                </p>
              </div>
            </div>
          </div>
        )}

        {/* Invoice Language Picker */}
        <div className="pt-3 border-t border-[var(--border-subtle)] flex flex-wrap items-center justify-between gap-3">
          <span className="text-xs font-semibold text-[var(--text-secondary)]">
            Invoice Language / बिलाची भाषा
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setInvoiceLang("en")}
              className={`h-9 px-4 rounded-full border text-xs font-semibold transition ${
                invoiceLang === "en"
                  ? "border-[var(--accent-primary)] bg-[var(--accent-primary)] text-white"
                  : "border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-primary)]"
              }`}
            >
              English
            </button>
            <button
              type="button"
              onClick={() => setInvoiceLang("mr")}
              className={`h-9 px-4 rounded-full border text-xs font-semibold transition ${
                invoiceLang === "mr"
                  ? "border-[var(--accent-primary)] bg-[var(--accent-primary)] text-white"
                  : "border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-primary)]"
              }`}
            >
              मराठी
            </button>
          </div>
        </div>

        <PrimaryButton
          size="lg"
          disabled={saving || cart.length === 0 || !calc}
          onClick={() => void handleCreateBill()}
          className="w-full h-14 text-base font-bold"
        >
          <CheckCircle2 className="h-5 w-5" />
          {saving ? t("easy.creating") : t("easy.createBill")}
        </PrimaryButton>
      </section>

      <QuickAddCustomerModal
        open={showAddCustomer}
        onClose={() => setShowAddCustomer(false)}
        onCreated={(cust) => {
          setAddedCustomers((prev) => [cust, ...prev.filter((c) => c.id !== cust.id)]);
          setCustomerId(String(cust.id));
        }}
      />

      <QuickAddItemModal
        open={showAddItem}
        onClose={() => setShowAddItem(false)}
        defaultCategoryId={selectedCategory.id}
        parentCategoryCode={selectedCategory.code}
        onCreated={(svc) => {
          setAddedServices((prev) => [svc, ...prev.filter((s) => s.id !== svc.id)]);
          addServiceToCart(svc);
        }}
      />
    </div>
  );
}

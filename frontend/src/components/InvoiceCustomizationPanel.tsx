import { useEffect, useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  CheckCircle2,
  Eye,
  Palette,
  Printer,
  RotateCcw,
  Save,
  Sliders,
  Trash2,
  Upload,
} from "lucide-react";
import {
  apiFetch,
  uploadTemplateAsset,
  type Invoice,
  type InvoiceTemplateConfig,
} from "../lib/api";
import { useAuth } from "../context/AuthContext";
import { DEFAULT_TEMPLATE_CONFIG, InvoiceTemplate } from "./InvoiceTemplate";
import { LoadingSkeleton, PrimaryButton, SecondaryButton } from "./ui";

const SAMPLE_PREVIEW_INVOICE: Invoice = {
  id: 0,
  invoice_number: "EAT/2026-27/0001",
  draft_reference: "DRAFT-PREVIEW",
  invoice_type: "TAX_INVOICE",
  customer: 0,
  customer_name: "SHAKTI SAGAR PRODUCTIONS",
  customer_mobile: "9876543210",
  customer_gstin: "27ADBFS8085M1ZD",
  customer_address: "4th Floor, 405, Casablanca CHS, Andheri West, Mumbai",
  booking: null,
  booking_reference: null,
  status: "ISSUED",
  invoice_date: "2026-12-17",
  place_of_supply_state: "Maharashtra",
  place_of_supply_state_code: "27",
  supply_type: "INTRA_STATE",
  subtotal_amount: "136000.00",
  discount_amount: "0.00",
  taxable_amount: "136000.00",
  cgst_amount: "3400.00",
  sgst_amount: "3400.00",
  igst_amount: "0.00",
  round_off_amount: "0.00",
  grand_total: "142800.00",
  amount_in_words: "Rupees One Lakh Forty Two Thousand Eight Hundred Only.",
  advance_received: "64000.00",
  paid_amount: "0.00",
  balance_due: "78800.00",
  payment_mode_summary: "Cash / UPI / Bank",
  items: [
    {
      description: "All Cottages Booking",
      sac_code: "996311",
      quantity: "8.00",
      unit_price: "16500.00",
      discount_amount: "0.00",
      taxable_value: "132000.00",
      gst_rate: "5.00",
    },
    {
      description: "Cottage Booking",
      sac_code: "996311",
      quantity: "1.00",
      unit_price: "4000.00",
      discount_amount: "0.00",
      taxable_value: "4000.00",
      gst_rate: "5.00",
    },
  ],
};

export function InvoiceCustomizationPanel() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const isAdmin =
    !user ||
    user.role_code === "SUPER_ADMIN" ||
    user.role_code === "ADMIN";

  const [tab, setTab] = useState<"branding" | "appearance" | "fields" | "footer">("branding");
  const [previewMode, setPreviewMode] = useState<"desktop" | "print">("desktop");
  const [draft, setDraft] = useState<InvoiceTemplateConfig>(DEFAULT_TEMPLATE_CONFIG);
  const [savedSnapshot, setSavedSnapshot] = useState<string>("");
  const [saving, setSaving] = useState(false);
  const [uploadingAsset, setUploadingAsset] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const { data, isLoading } = useQuery({
    queryKey: ["invoice-template-config"],
    queryFn: () => apiFetch<InvoiceTemplateConfig>("/invoice-template/"),
    retry: false,
  });

  useEffect(() => {
    if (data) {
      setDraft(data);
      setSavedSnapshot(JSON.stringify(data));
    }
  }, [data]);

  const isDirty = useMemo(() => {
    if (!savedSnapshot) return false;
    return JSON.stringify(draft) !== savedSnapshot;
  }, [draft, savedSnapshot]);

  useEffect(() => {
    if (!isDirty) return;
    const onBeforeUnload = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = "";
    };
    window.addEventListener("beforeunload", onBeforeUnload);
    return () => window.removeEventListener("beforeunload", onBeforeUnload);
  }, [isDirty]);

  const updateField = <K extends keyof InvoiceTemplateConfig>(
    key: K,
    value: InvoiceTemplateConfig[K]
  ) => {
    setMessage("");
    setError("");
    setDraft((prev) => ({ ...prev, [key]: value }));
  };

  const handleSave = async () => {
    setSaving(true);
    setError("");
    setMessage("");
    try {
      const { logo_url: _l, signature_image_url: _s, id: _id, ...payload } = draft;
      const updated = await apiFetch<InvoiceTemplateConfig>("/invoice-template/", {
        method: "PATCH",
        body: JSON.stringify(payload),
      });
      setDraft(updated);
      setSavedSnapshot(JSON.stringify(updated));
      setMessage("Invoice customization saved. Future invoices will use this template.");
      queryClient.invalidateQueries({ queryKey: ["invoice-template-config"] });
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSaving(false);
    }
  };

  const handleCancel = () => {
    if (savedSnapshot) {
      setDraft(JSON.parse(savedSnapshot) as InvoiceTemplateConfig);
      setMessage("");
      setError("");
    }
  };

  const handleReset = async () => {
    setSaving(true);
    setError("");
    setMessage("");
    try {
      const fresh = await apiFetch<InvoiceTemplateConfig>("/invoice-template/reset/", {
        method: "POST",
      });
      setDraft(fresh);
      setSavedSnapshot(JSON.stringify(fresh));
      setMessage("Template reset to default reference design.");
      queryClient.invalidateQueries({ queryKey: ["invoice-template-config"] });
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSaving(false);
    }
  };

  const handleAssetUpload = async (
    assetType: "logo" | "signature_image",
    file: File | undefined
  ) => {
    if (!file) return;
    setUploadingAsset(assetType);
    setError("");
    setMessage("");
    try {
      const updated = await uploadTemplateAsset(assetType, file);
      setDraft((prev) => ({
        ...prev,
        logo_url: updated.logo_url,
        signature_image_url: updated.signature_image_url,
      }));
      setSavedSnapshot((prev) => {
        if (!prev) return JSON.stringify(updated);
        const parsed = JSON.parse(prev) as InvoiceTemplateConfig;
        return JSON.stringify({
          ...parsed,
          logo_url: updated.logo_url,
          signature_image_url: updated.signature_image_url,
        });
      });
      setMessage(
        assetType === "logo" ? "Business logo updated." : "Authorized signature updated."
      );
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setUploadingAsset(null);
    }
  };

  const handleRemoveAsset = async (assetType: "logo" | "signature_image") => {
    setError("");
    setMessage("");
    try {
      const updated = await apiFetch<InvoiceTemplateConfig>(
        `/invoice-template/asset/?asset_type=${assetType}`,
        { method: "DELETE" }
      );
      setDraft((prev) => ({
        ...prev,
        logo_url: updated.logo_url,
        signature_image_url: updated.signature_image_url,
      }));
      setMessage(
        assetType === "logo" ? "Business logo removed." : "Authorized signature removed."
      );
    } catch (err) {
      setError((err as Error).message);
    }
  };

  if (isLoading) {
    return <LoadingSkeleton cards={0} rows={5} />;
  }

  return (
    <section className="ds-card p-6 space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 border-b border-[var(--border-subtle)] pb-4 print:hidden">
        <div className="flex items-center gap-3">
          <div className="h-10 w-10 rounded-full bg-[var(--accent-soft)] text-[var(--accent-primary)] flex items-center justify-center shrink-0">
            <Palette className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-base font-semibold text-[var(--text-primary)]">
                Invoice Customization
              </h2>
              {isDirty && (
                <span className="rounded-[var(--radius-pill)] bg-[var(--accent-soft)] text-[var(--accent-primary)] px-2.5 py-0.5 text-[11px] font-semibold">
                  Unsaved changes
                </span>
              )}
            </div>
            <p className="text-xs text-[var(--text-secondary)]">
              Customize logo, branding, layout, colors, and visible fields. Issued invoices keep their original snapshot.
            </p>
          </div>
        </div>

        {isAdmin && (
          <div className="flex flex-wrap items-center gap-2">
            <SecondaryButton size="sm" onClick={handleReset} disabled={saving}>
              <RotateCcw className="h-3.5 w-3.5" /> Reset to Default
            </SecondaryButton>
            {isDirty && (
              <SecondaryButton size="sm" onClick={handleCancel} disabled={saving}>
                Cancel
              </SecondaryButton>
            )}
            <PrimaryButton size="sm" onClick={handleSave} disabled={saving}>
              <Save className="h-3.5 w-3.5" /> {saving ? "Saving..." : "Save Changes"}
            </PrimaryButton>
          </div>
        )}
      </div>

      {error && (
        <div className="rounded-2xl bg-red-50 border border-red-200 p-3 text-xs text-red-700 flex items-center gap-2 print:hidden">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {error}
        </div>
      )}

      {message && (
        <div className="rounded-2xl bg-[#10B981]/10 border border-[#10B981]/30 p-3 text-xs text-[#065F46] flex items-center gap-2 print:hidden">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          {message}
        </div>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        {/* Left Editor Controls */}
        <div className="xl:col-span-5 space-y-5 print:hidden">
          <div className="flex flex-wrap gap-1.5 rounded-[var(--radius-pill)] border border-[var(--border-subtle)] bg-[var(--bg-canvas)]/60 p-1">
            {(
              [
                { id: "branding", label: "Branding" },
                { id: "appearance", label: "Appearance" },
                { id: "fields", label: "Fields" },
                { id: "footer", label: "Footer & Sign" },
              ] as const
            ).map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setTab(t.id)}
                className={`flex-1 px-3 py-1.5 rounded-[var(--radius-pill)] text-xs font-semibold transition ${
                  tab === t.id
                    ? "bg-[var(--accent-primary)] text-white"
                    : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>

          {tab === "branding" && (
            <div className="space-y-4">
              {/* Logo Upload */}
              <div className="rounded-2xl border border-[var(--border-subtle)] p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-[var(--text-primary)]">
                    Business Logo (PNG / JPG / WEBP, max 2MB)
                  </span>
                  {draft.logo_url && isAdmin && (
                    <button
                      type="button"
                      onClick={() => handleRemoveAsset("logo")}
                      className="text-xs text-red-600 hover:underline inline-flex items-center gap-1"
                    >
                      <Trash2 className="h-3 w-3" /> Remove
                    </button>
                  )}
                </div>
                <div className="flex items-center gap-4">
                  {draft.logo_url ? (
                    <img
                      src={draft.logo_url}
                      alt="Business Logo"
                      className="h-14 w-20 object-contain rounded-xl border border-[var(--border-subtle)] bg-white p-1"
                    />
                  ) : (
                    <div className="h-14 w-20 rounded-xl border border-dashed border-[var(--border-subtle)] bg-[var(--bg-canvas)] flex items-center justify-center text-[10px] text-[var(--text-secondary)]">
                      No Logo
                    </div>
                  )}
                  {isAdmin && (
                    <label className="inline-flex items-center gap-1.5 cursor-pointer rounded-[var(--radius-pill)] border border-[var(--border-subtle)] bg-white px-3.5 py-2 text-xs font-semibold text-[var(--text-primary)] hover:bg-[var(--bg-canvas)]">
                      <Upload className="h-3.5 w-3.5 text-[var(--accent-primary)]" />
                      {uploadingAsset === "logo" ? "Uploading..." : "Upload Logo"}
                      <input
                        type="file"
                        accept="image/jpeg,image/png,image/webp"
                        className="hidden"
                        onChange={(e) => handleAssetUpload("logo", e.target.files?.[0])}
                      />
                    </label>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-1 gap-3">
                <div>
                  <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                    Marathi Business Name
                  </label>
                  <input
                    disabled={!isAdmin}
                    value={draft.business_name_mr}
                    onChange={(e) => updateField("business_name_mr", e.target.value)}
                    className="ds-input"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                    English Business Name
                  </label>
                  <input
                    disabled={!isAdmin}
                    value={draft.business_name_en}
                    onChange={(e) => updateField("business_name_en", e.target.value)}
                    className="ds-input"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                    Registered Legal Entity
                  </label>
                  <input
                    disabled={!isAdmin}
                    value={draft.legal_entity_name}
                    onChange={(e) => updateField("legal_entity_name", e.target.value)}
                    className="ds-input"
                  />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                      GSTIN
                    </label>
                    <input
                      disabled={!isAdmin}
                      value={draft.gstin}
                      onChange={(e) => updateField("gstin", e.target.value.toUpperCase())}
                      className="ds-input"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                      PAN Number
                    </label>
                    <input
                      disabled={!isAdmin}
                      value={draft.pan_number}
                      onChange={(e) => updateField("pan_number", e.target.value.toUpperCase())}
                      className="ds-input"
                    />
                  </div>
                </div>
                <div>
                  <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                    Business Address
                  </label>
                  <textarea
                    rows={2}
                    disabled={!isAdmin}
                    value={draft.address}
                    onChange={(e) => updateField("address", e.target.value)}
                    className="ds-input"
                  />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                      Mobile
                    </label>
                    <input
                      disabled={!isAdmin}
                      value={draft.mobile}
                      onChange={(e) => updateField("mobile", e.target.value)}
                      className="ds-input"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                      Email
                    </label>
                    <input
                      type="email"
                      disabled={!isAdmin}
                      value={draft.email}
                      onChange={(e) => updateField("email", e.target.value)}
                      className="ds-input"
                    />
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-3 pt-1">
                  <div>
                    <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                      Bank Name
                    </label>
                    <input
                      disabled={!isAdmin}
                      value={draft.bank_name}
                      onChange={(e) => updateField("bank_name", e.target.value)}
                      className="ds-input"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                      Account Name
                    </label>
                    <input
                      disabled={!isAdmin}
                      value={draft.bank_account_name}
                      onChange={(e) => updateField("bank_account_name", e.target.value)}
                      className="ds-input"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                      Account No.
                    </label>
                    <input
                      disabled={!isAdmin}
                      value={draft.bank_account_number}
                      onChange={(e) => updateField("bank_account_number", e.target.value)}
                      className="ds-input"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                      IFSC Code
                    </label>
                    <input
                      disabled={!isAdmin}
                      value={draft.bank_ifsc}
                      onChange={(e) => updateField("bank_ifsc", e.target.value.toUpperCase())}
                      className="ds-input"
                    />
                  </div>
                </div>
              </div>
            </div>
          )}

          {tab === "appearance" && (
            <div className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                  Invoice Title
                </label>
                <input
                  disabled={!isAdmin}
                  value={draft.invoice_title}
                  onChange={(e) => updateField("invoice_title", e.target.value)}
                  className="ds-input"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                  Primary Invoice Color
                </label>
                <div className="flex items-center gap-2.5">
                  <input
                    type="color"
                    disabled={!isAdmin}
                    value={draft.primary_color}
                    onChange={(e) => updateField("primary_color", e.target.value)}
                    className="h-9 w-12 rounded-lg border border-[var(--border-subtle)] cursor-pointer"
                  />
                  <button
                    type="button"
                    disabled={!isAdmin}
                    onClick={() => updateField("primary_color", "#7F1D1D")}
                    className="px-3 py-1.5 rounded-[var(--radius-pill)] border border-[var(--border-subtle)] text-xs font-medium hover:bg-[var(--bg-canvas)]"
                  >
                    Reference Maroon
                  </button>
                  <button
                    type="button"
                    disabled={!isAdmin}
                    onClick={() => updateField("primary_color", "#F26841")}
                    className="px-3 py-1.5 rounded-[var(--radius-pill)] border border-[var(--border-subtle)] text-xs font-medium hover:bg-[var(--bg-canvas)]"
                  >
                    Brand Coral
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                    Header Layout
                  </label>
                  <select
                    disabled={!isAdmin}
                    value={draft.header_layout}
                    onChange={(e) =>
                      updateField(
                        "header_layout",
                        e.target.value as InvoiceTemplateConfig["header_layout"]
                      )
                    }
                    className="ds-input"
                  >
                    <option value="classic_split">Logo + Center Header</option>
                    <option value="centered">Centered Stacked</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                    Logo Size
                  </label>
                  <select
                    disabled={!isAdmin}
                    value={draft.logo_size}
                    onChange={(e) =>
                      updateField(
                        "logo_size",
                        e.target.value as InvoiceTemplateConfig["logo_size"]
                      )
                    }
                    className="ds-input"
                  >
                    <option value="sm">Small</option>
                    <option value="md">Medium</option>
                    <option value="lg">Large</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                    Logo Alignment
                  </label>
                  <select
                    disabled={!isAdmin}
                    value={draft.logo_alignment}
                    onChange={(e) =>
                      updateField(
                        "logo_alignment",
                        e.target.value as InvoiceTemplateConfig["logo_alignment"]
                      )
                    }
                    className="ds-input"
                  >
                    <option value="left">Left</option>
                    <option value="center">Center</option>
                    <option value="right">Right</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                    Business Name Alignment
                  </label>
                  <select
                    disabled={!isAdmin}
                    value={draft.business_name_alignment}
                    onChange={(e) =>
                      updateField(
                        "business_name_alignment",
                        e.target.value as InvoiceTemplateConfig["business_name_alignment"]
                      )
                    }
                    className="ds-input"
                  >
                    <option value="left">Left</option>
                    <option value="center">Center</option>
                    <option value="right">Right</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                    Table Header Style
                  </label>
                  <select
                    disabled={!isAdmin}
                    value={draft.table_header_style}
                    onChange={(e) =>
                      updateField(
                        "table_header_style",
                        e.target.value as InvoiceTemplateConfig["table_header_style"]
                      )
                    }
                    className="ds-input"
                  >
                    <option value="solid">Solid Accent</option>
                    <option value="tinted">Soft Tinted</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                    Font Size
                  </label>
                  <select
                    disabled={!isAdmin}
                    value={draft.font_size}
                    onChange={(e) =>
                      updateField(
                        "font_size",
                        e.target.value as InvoiceTemplateConfig["font_size"]
                      )
                    }
                    className="ds-input"
                  >
                    <option value="sm">Compact</option>
                    <option value="md">Standard</option>
                    <option value="lg">Large</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                    Margins &amp; Spacing
                  </label>
                  <select
                    disabled={!isAdmin}
                    value={draft.page_margin}
                    onChange={(e) =>
                      updateField(
                        "page_margin",
                        e.target.value as InvoiceTemplateConfig["page_margin"]
                      )
                    }
                    className="ds-input"
                  >
                    <option value="compact">Compact</option>
                    <option value="normal">Normal</option>
                    <option value="relaxed">Relaxed</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                    Border Style
                  </label>
                  <select
                    disabled={!isAdmin}
                    value={draft.border_style}
                    onChange={(e) =>
                      updateField(
                        "border_style",
                        e.target.value as InvoiceTemplateConfig["border_style"]
                      )
                    }
                    className="ds-input"
                  >
                    <option value="classic">Classic</option>
                    <option value="subtle">Subtle</option>
                  </select>
                </div>
              </div>
            </div>
          )}

          {tab === "fields" && (
            <div className="space-y-2.5 rounded-2xl border border-[var(--border-subtle)] p-4">
              <div className="flex items-center gap-2 pb-2 border-b border-[var(--border-subtle)]">
                <Sliders className="h-4 w-4 text-[var(--accent-primary)]" />
                <span className="text-xs font-semibold text-[var(--text-primary)]">
                  Visible Invoice Sections &amp; Fields
                </span>
              </div>
              {(
                [
                  ["show_logo", "Business Logo"],
                  ["show_marathi_name", "Marathi Business Name"],
                  ["use_bilingual_table_headers", "Marathi Table Column Headers"],
                  ["show_customer_address", "Customer Address"],
                  ["show_customer_gstin", "Customer GSTIN"],
                  ["show_sac_code", "SAC Code under Items"],
                  ["show_bank_details", "Bank Details Box"],
                  ["show_payment_summary", "Payment Summary Box"],
                  ["show_payment_details", "Payment Mode Line"],
                  ["show_amount_in_words", "Amount in Words"],
                  ["show_authorized_signature", "Authorized Signature"],
                  ["show_terms_and_conditions", "Terms & Conditions"],
                ] as const
              ).map(([key, label]) => (
                <label
                  key={key}
                  className="flex items-center justify-between py-1.5 text-xs text-[var(--text-primary)] cursor-pointer"
                >
                  <span>{label}</span>
                  <input
                    type="checkbox"
                    disabled={!isAdmin}
                    checked={Boolean(draft[key])}
                    onChange={(e) => updateField(key, e.target.checked)}
                    className="h-4 w-4 accent-[var(--accent-primary)]"
                  />
                </label>
              ))}
            </div>
          )}

          {tab === "footer" && (
            <div className="space-y-4">
              <div className="rounded-2xl border border-[var(--border-subtle)] p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-[var(--text-primary)]">
                    Authorized Signature Image
                  </span>
                  {draft.signature_image_url && isAdmin && (
                    <button
                      type="button"
                      onClick={() => handleRemoveAsset("signature_image")}
                      className="text-xs text-red-600 hover:underline inline-flex items-center gap-1"
                    >
                      <Trash2 className="h-3 w-3" /> Remove
                    </button>
                  )}
                </div>
                <div className="flex items-center gap-4">
                  {draft.signature_image_url ? (
                    <img
                      src={draft.signature_image_url}
                      alt="Signature"
                      className="h-12 w-28 object-contain rounded-xl border border-[var(--border-subtle)] bg-white p-1"
                    />
                  ) : (
                    <div className="h-12 w-28 rounded-xl border border-dashed border-[var(--border-subtle)] bg-[var(--bg-canvas)] flex items-center justify-center text-[10px] text-[var(--text-secondary)]">
                      No Signature
                    </div>
                  )}
                  {isAdmin && (
                    <label className="inline-flex items-center gap-1.5 cursor-pointer rounded-[var(--radius-pill)] border border-[var(--border-subtle)] bg-white px-3.5 py-2 text-xs font-semibold text-[var(--text-primary)] hover:bg-[var(--bg-canvas)]">
                      <Upload className="h-3.5 w-3.5 text-[var(--accent-primary)]" />
                      {uploadingAsset === "signature_image"
                        ? "Uploading..."
                        : "Upload Signature"}
                      <input
                        type="file"
                        accept="image/jpeg,image/png,image/webp"
                        className="hidden"
                        onChange={(e) =>
                          handleAssetUpload("signature_image", e.target.files?.[0])
                        }
                      />
                    </label>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                    Signature Position
                  </label>
                  <select
                    disabled={!isAdmin}
                    value={draft.signature_position}
                    onChange={(e) =>
                      updateField(
                        "signature_position",
                        e.target.value as InvoiceTemplateConfig["signature_position"]
                      )
                    }
                    className="ds-input"
                  >
                    <option value="right">Right</option>
                    <option value="left">Left</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                    Signature Label
                  </label>
                  <input
                    disabled={!isAdmin}
                    value={draft.authorized_signatory_label}
                    onChange={(e) =>
                      updateField("authorized_signatory_label", e.target.value)
                    }
                    className="ds-input"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                  Footer Text (Marathi / English)
                </label>
                <textarea
                  rows={3}
                  disabled={!isAdmin}
                  value={draft.footer_text}
                  onChange={(e) => updateField("footer_text", e.target.value)}
                  className="ds-input"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                  Terms &amp; Conditions
                </label>
                <textarea
                  rows={2}
                  disabled={!isAdmin}
                  value={draft.terms_and_conditions}
                  onChange={(e) => updateField("terms_and_conditions", e.target.value)}
                  placeholder="Optional terms printed at the bottom..."
                  className="ds-input"
                />
              </div>
            </div>
          )}
        </div>

        {/* Right Live Preview */}
        <div className="xl:col-span-7 space-y-3">
          <div className="flex items-center justify-between print:hidden">
            <div className="flex items-center gap-2 text-xs font-semibold text-[var(--text-primary)]">
              <Eye className="h-4 w-4 text-[var(--accent-primary)]" />
              <span>Live Invoice Preview (Sample Data)</span>
            </div>
            <div className="flex items-center gap-2">
              <div className="inline-flex rounded-[var(--radius-pill)] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-0.5 text-xs">
                <button
                  type="button"
                  onClick={() => setPreviewMode("desktop")}
                  className={`px-3 py-1 rounded-[var(--radius-pill)] font-medium ${
                    previewMode === "desktop"
                      ? "bg-white text-[var(--text-primary)] shadow-sm"
                      : "text-[var(--text-secondary)]"
                  }`}
                >
                  Desktop
                </button>
                <button
                  type="button"
                  onClick={() => setPreviewMode("print")}
                  className={`px-3 py-1 rounded-[var(--radius-pill)] font-medium ${
                    previewMode === "print"
                      ? "bg-white text-[var(--text-primary)] shadow-sm"
                      : "text-[var(--text-secondary)]"
                  }`}
                >
                  A4 Print
                </button>
              </div>
              <SecondaryButton size="sm" onClick={() => window.print()}>
                <Printer className="h-3.5 w-3.5" /> Test Print
              </SecondaryButton>
            </div>
          </div>

          <div
            className={`rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-canvas)]/70 p-3 sm:p-4 overflow-x-auto print:border-none print:bg-white print:p-0 ${
              previewMode === "print" ? "max-w-[210mm] mx-auto" : ""
            }`}
          >
            <InvoiceTemplate
              invoice={SAMPLE_PREVIEW_INVOICE}
              config={draft}
              compactPreview={previewMode === "desktop"}
            />
          </div>
        </div>
      </div>
    </section>
  );
}

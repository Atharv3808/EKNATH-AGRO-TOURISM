import { useEffect, useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, type Service, type ServiceCategoryRecord } from "../lib/api";
import { fetchAllPages } from "../lib/pagination";
import { Modal, PrimaryButton, SecondaryButton, useToast } from "./ui";

const UNITS = [
  { value: "UNIT", label: "Per Unit" },
  { value: "NIGHT", label: "Per Night" },
  { value: "DAY", label: "Per Day" },
  { value: "PLATE", label: "Per Plate / Person" },
  { value: "EVENT", label: "Per Event" },
  { value: "HOUR", label: "Per Hour" },
  { value: "FIXED", label: "Fixed" },
];

interface Props {
  open: boolean;
  onClose: () => void;
  onCreated: (service: Service) => void;
  defaultCategoryId?: number | null;
  parentCategoryCode?: string;
}

function generateItemCode(name: string): string {
  const base = name
    .toUpperCase()
    .replace(/[^A-Z0-9]+/g, "_")
    .replace(/^_|_$/g, "")
    .slice(0, 14);
  const suffix = Math.floor(100 + Math.random() * 900);
  return `${base || "ITEM"}_${suffix}`;
}

export function QuickAddItemModal({
  open,
  onClose,
  onCreated,
  defaultCategoryId,
  parentCategoryCode,
}: Props) {
  const queryClient = useQueryClient();
  const { toast } = useToast();

  const [name, setName] = useState("");
  const [nameMr, setNameMr] = useState("");
  const [code, setCode] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [description, setDescription] = useState("");
  const [unit, setUnit] = useState("UNIT");
  const [price, setPrice] = useState("");
  const [sacCode, setSacCode] = useState("");
  const [isActive, setIsActive] = useState(true);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  const { data: categories } = useQuery({
    queryKey: ["quick-add-item-categories"],
    queryFn: () => fetchAllPages<ServiceCategoryRecord>("/gst/categories/?is_active=true"),
    enabled: open,
  });

  useEffect(() => {
    if (!open) return;
    setName("");
    setNameMr("");
    setCode("");
    setCategoryId(defaultCategoryId ? String(defaultCategoryId) : "");
    setDescription("");
    setUnit("UNIT");
    setPrice("");
    setSacCode("");
    setIsActive(true);
    setError("");
  }, [open, defaultCategoryId]);

  const selectedCat = (categories || []).find((c) => String(c.id) === categoryId);
  const autoGst = selectedCat?.gst_summary;

  useEffect(() => {
    if (selectedCat?.gst_summary?.sac_code && !sacCode) {
      setSacCode(selectedCat.gst_summary.sac_code);
    }
  }, [selectedCat, sacCode]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (saving || !name.trim() || !categoryId) return;
    setError("");
    setSaving(true);
    try {
      const finalCode = (code.trim() || generateItemCode(name)).toUpperCase();
      const saved = await apiFetch<Service>("/services/", {
        method: "POST",
        body: JSON.stringify({
          name: name.trim(),
          name_mr: nameMr.trim(),
          code: finalCode,
          category: Number(categoryId),
          description: description.trim(),
          unit,
          base_price: price || "0.00",
          sac_code: sacCode.trim() || autoGst?.sac_code || "",
          is_active: isActive,
          is_addon: Boolean(parentCategoryCode),
          parent_category_codes: parentCategoryCode || "",
        }),
      });
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["services"] }),
        queryClient.invalidateQueries({ queryKey: ["services-list"] }),
        queryClient.invalidateQueries({ queryKey: ["services-billing"] }),
        queryClient.invalidateQueries({ queryKey: ["quick-bill-services"] }),
      ]);
      toast.success("Item saved and selected.");
      onCreated(saved);
      onClose();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Add New Item / Service"
      subtitle="Saved permanently in the database with automatic GST rules and immediately reusable in all future bookings and bills."
      maxWidth="lg"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && (
          <div role="alert" className="rounded-xl bg-red-50 border border-red-200 p-3 text-xs text-red-700">
            {error}
          </div>
        )}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <label className="field-label">
            Item Name (English) *
            <input
              required
              autoFocus
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g., Special Thali / Extra Heater"
              className="ds-input"
            />
          </label>
          <label className="field-label">
            Marathi Name (Optional)
            <input
              value={nameMr}
              onChange={(e) => setNameMr(e.target.value)}
              placeholder="उदा. स्पेशल थाळी"
              className="ds-input"
            />
          </label>
          <label className="field-label">
            GST Category *
            <select
              required
              value={categoryId}
              onChange={(e) => {
                setCategoryId(e.target.value);
                setSacCode("");
              }}
              className="ds-input"
            >
              <option value="">-- Select Category --</option>
              {(categories || []).map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                  {c.gst_summary ? ` (${c.gst_summary.gst_rate}%)` : ""}
                </option>
              ))}
            </select>
          </label>
          <label className="field-label">
            Default Price (GST Inclusive ₹) *
            <input
              required
              type="number"
              step="0.01"
              min="0"
              value={price}
              onChange={(e) => setPrice(e.target.value)}
              placeholder="0.00"
              className="ds-input"
            />
          </label>
          <label className="field-label">
            Unit
            <select value={unit} onChange={(e) => setUnit(e.target.value)} className="ds-input">
              {UNITS.map((u) => (
                <option key={u.value} value={u.value}>
                  {u.label}
                </option>
              ))}
            </select>
          </label>
          <label className="field-label">
            HSN / SAC Code (Optional)
            <input
              value={sacCode}
              onChange={(e) => setSacCode(e.target.value)}
              placeholder={autoGst?.sac_code || "Auto-filled from category"}
              className="ds-input font-mono"
            />
          </label>
          <label className="field-label">
            Item Code (Auto if blank)
            <input
              value={code}
              onChange={(e) => setCode(e.target.value.toUpperCase())}
              placeholder="Auto-generated"
              className="ds-input font-mono"
            />
          </label>
          <div className="flex items-end pb-2">
            <label className="inline-flex items-center gap-2 text-xs font-medium text-[var(--text-primary)] cursor-pointer">
              <input
                type="checkbox"
                checked={isActive}
                onChange={(e) => setIsActive(e.target.checked)}
                className="accent-[var(--accent-primary)]"
              />
              Active in bookings &amp; billing
            </label>
          </div>
          <label className="field-label sm:col-span-2">
            Description (Optional)
            <textarea
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Short description..."
              className="ds-input"
            />
          </label>
        </div>

        {autoGst && (
          <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--accent-soft)]/40 px-4 py-2.5 text-xs text-[var(--text-primary)]">
            <strong>Auto GST Applied:</strong> {autoGst.gst_rate}% (CGST {autoGst.cgst_rate}% + SGST {autoGst.sgst_rate}%) · SAC {autoGst.sac_code} · GST is extracted from the inclusive price.
          </div>
        )}

        <div className="flex justify-end gap-2.5 pt-2">
          <SecondaryButton onClick={onClose}>Cancel</SecondaryButton>
          <PrimaryButton type="submit" disabled={saving}>
            {saving ? "Saving..." : "Save & Select Item"}
          </PrimaryButton>
        </div>
      </form>
    </Modal>
  );
}

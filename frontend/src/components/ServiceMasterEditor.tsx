import { useState, type FormEvent, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { apiFetch, type Service, type ServiceCategoryRecord } from "../lib/api";
import { Modal, PrimaryButton, SecondaryButton } from "./ui";

const units = ["NIGHT", "DAY", "PLATE", "EVENT", "HOUR", "UNIT", "FIXED"];
type Form = { code: string; name: string; description: string; category: string; unit: string; base_price: string; sac_code: string; is_active: boolean };
const blank: Form = { code: "", name: "", description: "", category: "", unit: "UNIT", base_price: "0.00", sac_code: "", is_active: false };

export function ServiceMasterEditor({ categories, children }: { categories: ServiceCategoryRecord[]; children: (edit: (service?: Service) => void) => ReactNode }) {
  const client = useQueryClient();
  const [open, setOpen] = useState(false);
  const [id, setId] = useState<number | null>(null);
  const [form, setForm] = useState<Form>(blank);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const edit = (service?: Service) => {
    setId(service?.id ?? null);
    setForm(service ? { code: service.code, name: service.name, description: service.description || "",
      category: String(service.category || ""), unit: service.unit, base_price: service.base_price,
      sac_code: service.sac_code || "", is_active: service.is_active } : { ...blank });
    setError(""); setOpen(true);
  };
  const change = (key: keyof Form, value: string | boolean) => setForm(prev => ({ ...prev, [key]: value }));
  const save = async (e: FormEvent) => {
    e.preventDefault(); setSaving(true); setError("");
    try {
      await apiFetch(id ? `/services/${id}/` : "/services/", {
        method: id ? "PATCH" : "POST",
        body: JSON.stringify({ ...form, category: Number(form.category) }),
      });
      await client.invalidateQueries({ queryKey: ["services"] });
      await client.invalidateQueries({ queryKey: ["services-billing"] });
      await client.invalidateQueries({ queryKey: ["services-list"] });
      setOpen(false);
    } catch (err) { setError((err as Error).message); }
    finally { setSaving(false); }
  };
  const selectedCat = categories.find(c => String(c.id) === form.category);
  const autoGst = selectedCat?.gst_summary;
  return <>
    {children(edit)}
    <Modal open={open} onClose={() => setOpen(false)} title={id ? "Edit service" : "Add service"}
      subtitle="Default prices are GST-inclusive. The selected GST category determines tax rates automatically." maxWidth="lg">
      <form onSubmit={save} className="space-y-4">
        {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
        <div className="grid sm:grid-cols-2 gap-3">
          <label className="field-label">Item code<input required className="ds-input" value={form.code} onChange={e => change("code", e.target.value.toUpperCase())} /></label>
          <label className="field-label">Service name<input required className="ds-input" value={form.name} onChange={e => change("name", e.target.value)} /></label>
          <label className="field-label">GST category<select required className="ds-input" value={form.category} onChange={e => change("category", e.target.value)}>
            <option value="">Select category</option>{categories.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select></label>
          <label className="field-label">Unit<select className="ds-input" value={form.unit} onChange={e => change("unit", e.target.value)}>
            {units.map(u => <option key={u}>{u}</option>)}
          </select></label>
          <label className="field-label">Default Price (GST Inclusive ₹)<input required type="number" min="0" step=".01" className="ds-input" value={form.base_price} onChange={e => change("base_price", e.target.value)} /></label>
          <label className="field-label">SAC code<input className="ds-input" value={form.sac_code} placeholder={autoGst?.sac_code || ""} onChange={e => change("sac_code", e.target.value)} /></label>
        </div>
        {autoGst && (
          <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--accent-soft)]/40 px-4 py-2.5 text-xs text-[var(--text-primary)]">
            <strong>Automatic GST Rule:</strong> {autoGst.gst_rate}% (CGST {autoGst.cgst_rate}% + SGST {autoGst.sgst_rate}%) · SAC {autoGst.sac_code} · GST is extracted automatically from the inclusive price.
          </div>
        )}
        <label className="field-label">Description<textarea className="ds-input" value={form.description} onChange={e => change("description", e.target.value)} /></label>
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={form.is_active} onChange={e => change("is_active", e.target.checked)} /> Active in billing</label>
        <div className="flex justify-end gap-2"><SecondaryButton onClick={() => setOpen(false)}>Cancel</SecondaryButton>
          <PrimaryButton type="submit" disabled={saving}>{saving ? "Saving…" : "Save service"}</PrimaryButton></div>
      </form>
    </Modal>
  </>;
}

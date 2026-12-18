import { useEffect, useRef, useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { SlidersHorizontal } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiFetch, type PaginatedResponse } from "../lib/api";
import { Modal, PrimaryButton, SecondaryButton } from "./ui";
import { StatusBadge } from "./StatusBadge";

interface Configuration { id: number; code: string; name: string }
interface Rule {
  id: number; configuration: number; version_number: number; gst_rate: string;
  cgst_rate: string; sgst_rate: string; itc_eligible: boolean; effective_from: string;
  approval_status: string; legal_reference: string; unit_rate_threshold_min: string | null;
  verified_by_ca: boolean;
  unit_rate_threshold_max: string | null; applicability_conditions: string;
}
async function allPages<T>(path: string): Promise<T[]> {
  const rows: T[] = [];
  for (let page = 1; ; page++) {
    const data = await apiFetch<PaginatedResponse<T>>(`${path}?${new URLSearchParams({ page: String(page) })}`);
    rows.push(...data.results);
    if (!data.next) return rows;
  }
}
const today = () => {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata", year: "numeric", month: "2-digit", day: "2-digit",
  }).formatToParts(new Date());
  const part = (type: Intl.DateTimeFormatPartTypes) => parts.find(p => p.type === type)?.value || "";
  return `${part("year")}-${part("month")}-${part("day")}`;
};

export function GSTRateManager({ configurationId }: { configurationId?: number }) {
  const { user } = useAuth();
  const allowed = ["SUPER_ADMIN", "ADMIN"].includes(user?.role_code || "");
  const client = useQueryClient();
  const [open, setOpen] = useState(false);
  const [config, setConfig] = useState("");
  const [rate, setRate] = useState("");
  const [date, setDate] = useState(today);
  const [min, setMin] = useState("");
  const [max, setMax] = useState("");
  const [itc, setItc] = useState(false);
  const [caVerified, setCaVerified] = useState(false);
  const [reference, setReference] = useState("");
  const [conditions, setConditions] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const initializeSelection = useRef(false);
  const configs = useQuery({ queryKey: ["gst-master-configs"], queryFn: () => allPages<Configuration>("/gst/configurations/"), enabled: open && allowed });
  const rules = useQuery({ queryKey: ["gst-master-rules"], queryFn: () => allPages<Rule>("/gst/rule-versions/"), enabled: open && allowed });
  const history = (rules.data || []).filter(r => String(r.configuration) === config).sort((a, b) => b.version_number - a.version_number);
  const choose = (id: string) => {
    setConfig(id); setError(""); setNotice(""); setCaVerified(false);
    const r = (rules.data || []).filter(x => String(x.configuration) === id).sort((a, b) => b.version_number - a.version_number)[0];
    setRate(r?.gst_rate || ""); setMin(r?.unit_rate_threshold_min || ""); setMax(r?.unit_rate_threshold_max || "");
    setItc(r?.itc_eligible || false); setReference(""); setConditions(r?.applicability_conditions || ""); setDate(today());
  };
  useEffect(() => {
    if (open && rules.data && initializeSelection.current) {
      initializeSelection.current = false;
      choose(configurationId ? String(configurationId) : "");
    }
  }, [open, rules.data, configurationId]);
  const refresh = async () => {
    await Promise.all([
      client.invalidateQueries({ queryKey: ["gst-master-rules"] }),
      client.invalidateQueries({ queryKey: ["gst-rules"] }),
      client.invalidateQueries({ queryKey: ["services-billing"] }),
      client.invalidateQueries({ queryKey: ["gst-categories-billing"] }),
      client.invalidateQueries({ queryKey: ["booking-billing-preview"] }),
      client.invalidateQueries({ queryKey: ["booking-billing-subset"] }),
      client.invalidateQueries({ queryKey: ["booking-form-tax"] }),
    ]);
  };
  const save = async (e: FormEvent) => {
    e.preventDefault(); setError(""); setNotice(""); setBusy(true);
    try {
      const total = Number(rate);
      if (!Number.isFinite(total) || total < 0 || total > 100) throw new Error("Enter a GST rate between 0 and 100.");
      const central = Math.round(total * 50) / 100;
      await apiFetch("/gst/rule-versions/", { method: "POST", body: JSON.stringify({
        configuration: Number(config), version_number: Math.max(0, ...history.map(r => r.version_number)) + 1,
        gst_rate: total.toFixed(2), cgst_rate: central.toFixed(2), sgst_rate: (total - central).toFixed(2),
        igst_rate: total.toFixed(2), effective_from: date, unit_rate_threshold_min: min || null,
        unit_rate_threshold_max: max || null, itc_eligible: itc,
        legal_reference: reference, applicability_conditions: conditions,
      }) });
      await refresh();
      setReference("");
      setNotice("Draft saved. Approve it after reviewing the applicable notification.");
    } catch (err) { setError((err as Error).message); }
    finally { setBusy(false); }
  };
  const approve = async (rule: Rule) => {
    const legal = rule.legal_reference || window.prompt("Enter the reviewed notification or legal reference.") || "";
    if (!legal.trim() || !window.confirm("Confirm the applicable notification, rate and conditions have been reviewed.")) return;
    setBusy(true); setError(""); setNotice("");
    try {
      await apiFetch(`/gst/rule-versions/${rule.id}/approve/`, {
        method: "POST", body: JSON.stringify({ verified_by_ca: caVerified, legal_reference: legal.trim() }),
      });
      await refresh();
      setNotice("Rule approved. It will apply to eligible invoices from its effective date.");
    } catch (err) { setError((err as Error).message); }
    finally { setBusy(false); }
  };
  if (!allowed) return null;
  return <>
    <SecondaryButton onClick={() => { initializeSelection.current = true; setOpen(true); setError(""); setNotice(""); }}><SlidersHorizontal size={16} /> {configurationId ? "Review GST setup" : "Manage GST rates"}</SecondaryButton>
    <Modal open={open} onClose={() => setOpen(false)} title="Manage GST rates" maxWidth="xl"
      subtitle="Review the applicable notification before approving a rule. Issued invoices retain their original tax.">
      {error && <p role="alert" className="mb-3 text-sm text-red-700">{error}</p>}
      {notice && <p role="status" className="mb-3 text-sm text-[var(--accent-primary)]">{notice}</p>}
      {(configs.isError || rules.isError) && <p role="alert" className="text-red-700">Could not load GST settings. Please retry.</p>}
      <form onSubmit={save} className="space-y-4">
        <label className="field-label">GST configuration
          <select required className="ds-input" value={config} onChange={e => choose(e.target.value)}>
            <option value="">Select a configuration</option>
            {configs.data?.map(c => <option key={c.id} value={c.id}>{c.name} ({c.code})</option>)}
          </select>
        </label>
        {config && <>
          <div className="grid sm:grid-cols-2 gap-3">
            <label className="field-label">Total GST %<input required type="number" min="0" max="100" step=".01" className="ds-input" value={rate} onChange={e => setRate(e.target.value)} /></label>
            <label className="field-label">Effective from<input required type="date" className="ds-input" value={date} onChange={e => setDate(e.target.value)} /></label>
            <label className="field-label">Minimum unit price (optional)<input type="number" min="0" step=".01" className="ds-input" value={min} onChange={e => setMin(e.target.value)} /></label>
            <label className="field-label">Maximum unit price (optional)<input type="number" min="0" step=".01" className="ds-input" value={max} onChange={e => setMax(e.target.value)} /></label>
          </div>
          <p className="text-sm text-[var(--text-secondary)]">CGST {rate ? (Number(rate) / 2).toFixed(2) : "—"}% · SGST {rate ? (Number(rate) / 2).toFixed(2) : "—"}% · IGST {rate || "—"}%</p>
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={itc} onChange={e => setItc(e.target.checked)} /> ITC eligible</label>
          <label className="field-label">Legal reference<input className="ds-input" value={reference} onChange={e => setReference(e.target.value)} placeholder="Notification / reviewed reference" /></label>
          <label className="field-label">Applicability conditions<textarea className="ds-input" value={conditions} onChange={e => setConditions(e.target.value)} /></label>
          <PrimaryButton type="submit" disabled={busy || !rules.data}>Save new draft version</PrimaryButton>
        </>}
      </form>
      {config && <section className="mt-5 space-y-2 border-t border-[var(--border-subtle)] pt-4">
        <h3 className="font-semibold">Version history</h3>
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={caVerified} onChange={e => setCaVerified(e.target.checked)} /> Record CA verification for the version being approved</label>
        {!history.length && <p className="text-sm">No versions yet.</p>}
        {history.map(r => <div key={r.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-[var(--bg-canvas)] p-3">
          <span className="text-sm">v{r.version_number} · {r.gst_rate}% · {r.effective_from}</span>
          <StatusBadge status={r.approval_status} />
          {r.approval_status === "APPROVED" && !r.verified_by_ca && <span className="text-xs text-amber-700">CA verification not recorded. Review the reference and applicability.</span>}
          {(["DRAFT", "PENDING_APPROVAL"].includes(r.approval_status) || (r.approval_status === "APPROVED" && !r.verified_by_ca)) && <SecondaryButton size="sm" disabled={busy} onClick={() => void approve(r)}>Approve after review</SecondaryButton>}
        </div>)}
      </section>}
    </Modal>
  </>;
}

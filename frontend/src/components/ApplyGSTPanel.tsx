import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "../lib/api";
import { gstStates } from "../lib/gstStates";

interface Option {
  rule_id: number;
  name: string;
  sac_code: string;
  gst_rate: string;
  total_tax: string;
  cgst_amount: string;
  sgst_amount: string;
  igst_amount: string;
}
interface Line {
  item_id: number;
  description: string;
  taxable_value: string;
  options: Option[];
  suggested_rule_id: number | null;
}
interface Preview { place_of_supply_state_code: string; lines: Line[] }

export function ApplyGSTPanel({ invoiceId, initialState, embedded = false, onClose }: {
  invoiceId: number; initialState: string; embedded?: boolean; onClose?: () => void;
}) {
  const [open, setOpen] = useState(embedded);
  const [pos, setPos] = useState(initialState);
  const [selections, setSelections] = useState<Record<string, number>>({});
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const navigate = useNavigate();
  const cache = useQueryClient();
  const preview = useQuery({
    queryKey: ["gst-adjustment", invoiceId, pos],
    queryFn: () => apiFetch<Preview>(`/invoices/${invoiceId}/apply-gst/?place_of_supply_state_code=${pos}`),
    enabled: open, retry: false, staleTime: 0,
  });
  useEffect(() => {
    if (!preview.data) return;
    setSelections(Object.fromEntries(preview.data.lines
      .filter(line => line.suggested_rule_id !== null)
      .map(line => [String(line.item_id), line.suggested_rule_id as number])));
  }, [preview.data]);

  const total = (preview.data?.lines || []).reduce((sum, line) =>
    sum + Number(line.options.find(o => o.rule_id === selections[String(line.item_id)])?.total_tax || 0), 0);

  const apply = async () => {
    if (saving || !Object.keys(selections).length) return;
    setSaving(true);
    setError("");
    try {
      const note = await apiFetch<{ id: number }>(`/invoices/${invoiceId}/apply-gst/`, {
        method: "POST", body: JSON.stringify({ place_of_supply_state_code: pos, lines: selections }),
      });
      await cache.invalidateQueries({ queryKey: ["invoices"] });
      await cache.invalidateQueries({ queryKey: ["gst-adjustment", invoiceId] });
      cache.invalidateQueries({ queryKey: ["report-gst"] });
      onClose?.();
      navigate(`/invoices/${note.id}`);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSaving(false);
    }
  };

  if (!open) return <button type="button" className="ds-input w-auto font-semibold print:hidden" onClick={() => setOpen(true)}>Apply GST</button>;
  return (
    <section className="ds-card p-5 space-y-4 print:hidden max-w-[210mm] mx-auto">
      <div className="flex justify-between items-center">
        <h2 className="font-semibold">Apply GST to this invoice</h2>
        <button type="button" disabled={saving} onClick={() => onClose ? onClose() : setOpen(false)}>Close</button>
      </div>
      <p className="text-sm">Select the applicable rule for each line. GST is calculated on the saved taxable value. Applying it issues a linked tax-only debit note and keeps the original invoice intact.</p>
      <label className="block text-sm">Place of supply
        <select className="ds-input mt-1" value={pos} onChange={e => setPos(e.target.value)}>
          {Object.entries(gstStates).map(([code, name]) => <option key={code} value={code}>{name} ({code})</option>)}
        </select>
      </label>
      {preview.isLoading && <p>Loading GST rules…</p>}
      {preview.error && <p role="alert">{(preview.error as Error).message}</p>}
      {preview.data?.lines.length === 0 && <p>No eligible unadjusted lines remain. Tax-inclusive lines require a separate correction.</p>}
      {preview.data?.lines.map(line => {
        const selected = line.options.find(o => o.rule_id === selections[String(line.item_id)]);
        return <div key={line.item_id} className="border border-[var(--border-subtle)] rounded-xl p-3 space-y-2">
          <p className="font-medium">{line.description} · ₹{line.taxable_value}</p>
          <select aria-label={`GST rule for ${line.description}`} className="ds-input" value={selections[String(line.item_id)] || ""}
            onChange={e => setSelections(prev => {
              const next = { ...prev };
              if (e.target.value) next[String(line.item_id)] = Number(e.target.value);
              else delete next[String(line.item_id)];
              return next;
            })}>
            <option value="">Select GST rule</option>
            {line.options.map(o => <option key={o.rule_id} value={o.rule_id}>{o.name} · {o.gst_rate}% · SAC {o.sac_code || "—"}</option>)}
          </select>
          {selected && <p className="text-xs">CGST ₹{selected.cgst_amount} · SGST ₹{selected.sgst_amount} · IGST ₹{selected.igst_amount}</p>}
        </div>;
      })}
      <p className="font-semibold">GST to issue ₹{total.toFixed(2)}</p>
      {error && <p role="alert" className="text-red-700">{error}</p>}
      <button type="button" className="ds-input w-auto font-semibold" disabled={saving || preview.isFetching || total <= 0}
        onClick={apply}>{saving ? "Applying…" : "Apply GST & issue debit note"}</button>
    </section>
  );
}

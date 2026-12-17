import { CheckCircle2 } from "lucide-react";
import { PrimaryButton, SecondaryButton } from "./ui";

interface InvoiceSummaryProps {
  taxableAmount: string;
  cgstAmount: string;
  sgstAmount: string;
  igstAmount: string;
  grandTotal: string;
  advanceReceived: string;
  onAdvanceChange: (val: string) => void;
  balanceDue: number;
  saving: boolean;
  onIssue: () => void;
  onSaveDraft: () => void;
}

export function InvoiceSummary({
  taxableAmount,
  cgstAmount,
  sgstAmount,
  igstAmount,
  grandTotal,
  advanceReceived,
  onAdvanceChange,
  balanceDue,
  saving,
  onIssue,
  onSaveDraft,
}: InvoiceSummaryProps) {
  return (
    <aside className="ds-card p-6 space-y-5 h-fit lg:sticky lg:top-24">
      <div className="flex items-center justify-between border-b border-[var(--border-subtle)] pb-3">
        <div>
          <h2 className="text-base font-semibold text-[var(--text-primary)]">
            Invoice Summary
          </h2>
          <p className="text-xs text-[var(--text-secondary)]">
            Backend calculated GST breakdown
          </p>
        </div>
        <span className="inline-flex items-center gap-1 rounded-[var(--radius-pill)] bg-[var(--accent-success)]/15 text-[var(--accent-success)] px-2.5 py-0.5 text-[11px] font-semibold">
          <CheckCircle2 className="h-3 w-3" /> GST Ready
        </span>
      </div>

      <div className="space-y-2.5 text-sm">
        <div className="flex justify-between">
          <span className="text-[var(--text-secondary)]">Taxable Amount</span>
          <span className="font-medium text-[var(--text-primary)]">₹{taxableAmount}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-[var(--text-secondary)]">CGST</span>
          <span className="font-medium text-[var(--text-primary)]">₹{cgstAmount}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-[var(--text-secondary)]">SGST</span>
          <span className="font-medium text-[var(--text-primary)]">₹{sgstAmount}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-[var(--text-secondary)]">IGST</span>
          <span className="font-medium text-[var(--text-primary)]">₹{igstAmount}</span>
        </div>
        <div className="flex justify-between border-t border-[var(--border-subtle)] pt-3 font-bold text-base">
          <span className="text-[var(--text-primary)]">Grand Total</span>
          <span className="text-[var(--accent-primary)]">₹{grandTotal}</span>
        </div>
      </div>

      <div>
        <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1.5">
          Less: Advance Received (₹)
        </label>
        <input
          type="number"
          step="0.01"
          min="0"
          value={advanceReceived}
          onChange={(e) => onAdvanceChange(e.target.value)}
          className="ds-input"
        />
      </div>

      <div className="flex justify-between items-center text-sm font-bold border-t border-[var(--border-subtle)] pt-3">
        <span className="text-[var(--text-primary)]">Balance Due</span>
        <span className="text-[var(--accent-primary)] text-base">₹{balanceDue.toFixed(2)}</span>
      </div>

      <div className="space-y-2.5 pt-1">
        <PrimaryButton
          onClick={onIssue}
          disabled={saving}
          className="w-full"
          size="lg"
        >
          {saving ? "Processing..." : "Finalize & Issue Invoice"}
        </PrimaryButton>
        <SecondaryButton
          onClick={onSaveDraft}
          disabled={saving}
          className="w-full"
        >
          Save as Draft
        </SecondaryButton>
      </div>
    </aside>
  );
}

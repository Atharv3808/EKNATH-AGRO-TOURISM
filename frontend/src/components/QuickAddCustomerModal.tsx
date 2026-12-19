import { useEffect, useState, type FormEvent } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { AlertTriangle } from "lucide-react";
import { apiFetch, type Customer } from "../lib/api";
import { gstStates } from "../lib/gstStates";
import { Modal, PrimaryButton, SecondaryButton, useToast } from "./ui";

interface Props {
  open: boolean;
  onClose: () => void;
  onCreated: (customer: Customer) => void;
  initialCustomer?: Customer | null;
}

export function QuickAddCustomerModal({ open, onClose, onCreated, initialCustomer }: Props) {
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const isEdit = Boolean(initialCustomer);

  const [name, setName] = useState("");
  const [mobile, setMobile] = useState("");
  const [altMobile, setAltMobile] = useState("");
  const [address, setAddress] = useState("");
  const [email, setEmail] = useState("");
  const [gstin, setGstin] = useState("");
  const [stateCode, setStateCode] = useState("27");
  const [allowDuplicate, setAllowDuplicate] = useState(false);
  const [duplicates, setDuplicates] = useState<Customer[]>([]);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open) return;
    setName(initialCustomer?.name || "");
    setMobile(initialCustomer?.mobile || "");
    setAltMobile(initialCustomer?.alternate_mobile || "");
    setAddress(initialCustomer?.address || "");
    setEmail(initialCustomer?.email || "");
    setGstin(initialCustomer?.gstin || "");
    setStateCode(initialCustomer?.state_code || "27");
    setAllowDuplicate(false);
    setDuplicates([]);
    setError("");
  }, [open, initialCustomer]);

  // Live duplicate-mobile check against backend PostgreSQL/SQLite
  useEffect(() => {
    const clean = mobile.trim();
    if (!open || clean.length < 10) {
      setDuplicates([]);
      return;
    }
    let active = true;
    const timer = setTimeout(async () => {
      try {
        const res = await apiFetch<{ duplicates: Customer[] }>(
          `/customers/check-duplicate/?mobile=${encodeURIComponent(clean)}${initialCustomer ? `&exclude_id=${initialCustomer.id}` : ""}`
        );
        if (active) setDuplicates(res.duplicates || []);
      } catch {
        if (active) setDuplicates([]);
      }
    }, 250);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [open, mobile, initialCustomer]);

  const invalidate = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["customers"] }),
      queryClient.invalidateQueries({ queryKey: ["customers-list"] }),
      queryClient.invalidateQueries({ queryKey: ["customers-billing"] }),
      queryClient.invalidateQueries({ queryKey: ["customers-payments"] }),
      queryClient.invalidateQueries({ queryKey: ["quick-bill-customers"] }),
    ]);
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (saving) return;
    setError("");
    setSaving(true);
    try {
      const saved = await apiFetch<Customer>(
        isEdit ? `/customers/${initialCustomer!.id}/` : "/customers/",
        {
          method: isEdit ? "PATCH" : "POST",
          body: JSON.stringify({
            name: name.trim(),
            mobile: mobile.trim(),
            alternate_mobile: altMobile.trim(),
            address: address.trim(),
            email: email.trim(),
            gstin: gstin.trim().toUpperCase(),
            state_code: stateCode,
            state: gstStates[stateCode] || "Maharashtra",
            customer_type: gstin.trim() ? "BUSINESS" : "INDIVIDUAL",
            ...(allowDuplicate ? { allow_duplicate: true } : {}),
          }),
        }
      );
      await invalidate();
      toast.success(isEdit ? "Customer updated." : "Customer saved and selected.");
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
      title={isEdit ? "Edit Customer" : "Add New Customer"}
      subtitle="Saved permanently to the database and immediately reusable across all bookings and bills."
      maxWidth="lg"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && (
          <div role="alert" className="rounded-xl bg-red-50 border border-red-200 p-3 text-xs text-red-700">
            {error}
          </div>
        )}

        {duplicates.length > 0 && (
          <div role="status" className="rounded-xl bg-amber-50 border border-amber-300 p-3 text-xs text-amber-900 space-y-2">
            <div className="flex items-center gap-2 font-semibold">
              <AlertTriangle className="h-4 w-4 shrink-0" />
              <span>A customer with this mobile number already exists:</span>
            </div>
            {duplicates.map((dup) => (
              <div key={dup.id} className="flex flex-wrap items-center justify-between gap-2 bg-white/80 rounded-lg px-3 py-1.5 border border-amber-200">
                <span>
                  <strong>{dup.name}</strong> ({dup.mobile})
                </span>
                {!isEdit && (
                  <button
                    type="button"
                    onClick={() => {
                      onCreated(dup);
                      onClose();
                    }}
                    className="font-bold text-[var(--accent-primary)] hover:underline"
                  >
                    Use Existing Customer
                  </button>
                )}
              </div>
            ))}
            <label className="inline-flex items-center gap-2 cursor-pointer pt-1">
              <input
                type="checkbox"
                checked={allowDuplicate}
                onChange={(e) => setAllowDuplicate(e.target.checked)}
                className="accent-[var(--accent-primary)]"
              />
              <span>Save as a separate customer record anyway</span>
            </label>
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <label className="field-label sm:col-span-2">
            Customer Name *
            <input
              required
              autoFocus
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g., Rajesh Patil / पाटील सर"
              className="ds-input"
            />
          </label>
          <label className="field-label">
            Mobile Number *
            <input
              required
              type="tel"
              value={mobile}
              onChange={(e) => setMobile(e.target.value)}
              placeholder="10-digit mobile number"
              className="ds-input"
            />
          </label>
          <label className="field-label">
            Alternate Mobile (Optional)
            <input
              type="tel"
              value={altMobile}
              onChange={(e) => setAltMobile(e.target.value)}
              placeholder="Optional alternate number"
              className="ds-input"
            />
          </label>
          <label className="field-label">
            Email (Optional)
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="customer@example.com"
              className="ds-input"
            />
          </label>
          <label className="field-label">
            GSTIN (Optional)
            <input
              value={gstin}
              onChange={(e) => {
                const v = e.target.value.toUpperCase();
                setGstin(v);
                if (gstStates[v.slice(0, 2)]) setStateCode(v.slice(0, 2));
              }}
              placeholder="15-character GSTIN"
              className="ds-input font-mono"
            />
          </label>
          <label className="field-label">
            State
            <select
              value={stateCode}
              onChange={(e) => setStateCode(e.target.value)}
              className="ds-input"
            >
              {Object.entries(gstStates).map(([code, label]) => (
                <option key={code} value={code}>
                  {label} ({code})
                </option>
              ))}
            </select>
          </label>
          <label className="field-label sm:col-span-2">
            Address (Optional)
            <textarea
              rows={2}
              value={address}
              onChange={(e) => setAddress(e.target.value)}
              placeholder="Full address (English or मराठी)"
              className="ds-input"
            />
          </label>
        </div>

        <div className="flex justify-end gap-2.5 pt-2">
          <SecondaryButton onClick={onClose}>Cancel</SecondaryButton>
          <PrimaryButton type="submit" disabled={saving || (duplicates.length > 0 && !allowDuplicate)}>
            {saving ? "Saving..." : isEdit ? "Update Customer" : "Save & Select Customer"}
          </PrimaryButton>
        </div>
      </form>
    </Modal>
  );
}

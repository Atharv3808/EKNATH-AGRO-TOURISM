import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, FileDown, Printer } from "lucide-react";
import { apiFetch, downloadAuthenticatedFile, type Invoice } from "../lib/api";
import { LoadingSkeleton, PageHeader, PrimaryButton, SecondaryButton } from "../components/ui";
import { StatusBadge } from "../components/StatusBadge";
import { InvoiceTemplate } from "../components/InvoiceTemplate";

export function InvoiceDetailPage() {
  const { id } = useParams();
  const queryClient = useQueryClient();
  const [cancelReason, setCancelReason] = useState("");
  const [error, setError] = useState("");

  const { data: invoice, isLoading } = useQuery({
    queryKey: ["invoice", id],
    queryFn: () => apiFetch<Invoice>(`/invoices/${id}/`),
  });

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ["invoice", id] });
    queryClient.invalidateQueries({ queryKey: ["invoices"] });
  };

  const handleIssue = async () => {
    setError("");
    try {
      await apiFetch(`/invoices/${id}/issue/`, { method: "POST" });
      refresh();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleCancel = async () => {
    setError("");
    try {
      await apiFetch(`/invoices/${id}/cancel/`, {
        method: "POST",
        body: JSON.stringify({ cancellation_reason: cancelReason }),
      });
      refresh();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  if (isLoading || !invoice) {
    return <LoadingSkeleton cards={0} rows={6} />;
  }

  return (
    <div className="space-y-6">
      <div className="print:hidden">
        <PageHeader
          title={invoice.invoice_number || invoice.draft_reference}
          subtitle={`${invoice.invoice_type.replace(/_/g, " ")} • ${invoice.invoice_date}`}
          actions={
            <>
              <StatusBadge status={invoice.status} />
              {invoice.status === "DRAFT" && (
                <PrimaryButton onClick={handleIssue}>Issue Invoice</PrimaryButton>
              )}
              <SecondaryButton
                onClick={async () => {
                  setError("");
                  try {
                    const name = (invoice.invoice_number || invoice.draft_reference).replace(
                      /\//g,
                      "_"
                    );
                    await downloadAuthenticatedFile(`/invoices/${invoice.id}/pdf/`, `${name}.pdf`);
                  } catch (err) {
                    setError((err as Error).message);
                  }
                }}
              >
                <FileDown className="h-4 w-4" /> Download PDF
              </SecondaryButton>
              <SecondaryButton onClick={() => window.print()}>
                <Printer className="h-4 w-4" /> Print
              </SecondaryButton>
              <Link to="/invoices">
                <SecondaryButton>
                  <ArrowLeft className="h-4 w-4" /> Back
                </SecondaryButton>
              </Link>
            </>
          }
        />
      </div>

      {error && (
        <div className="ds-card border-red-200 bg-red-50/70 p-4 text-sm text-red-700 print:hidden">
          {error}
        </div>
      )}

      <InvoiceTemplate invoice={invoice} config={invoice.template_config} />

      {invoice.status === "ISSUED" && (
        <section className="ds-card border-red-200 p-5 space-y-3 print:hidden max-w-[210mm] mx-auto">
          <p className="text-sm font-semibold text-red-700">Cancel Issued Invoice</p>
          <div className="flex flex-col sm:flex-row gap-3">
            <input
              type="text"
              placeholder="Cancellation reason..."
              value={cancelReason}
              onChange={(e) => setCancelReason(e.target.value)}
              className="ds-input flex-1"
            />
            <button
              type="button"
              onClick={handleCancel}
              className="h-10 rounded-[var(--radius-pill)] bg-red-600 px-5 text-sm font-semibold text-white hover:bg-red-700 transition shrink-0"
            >
              Cancel Invoice
            </button>
          </div>
        </section>
      )}
    </div>
  );
}

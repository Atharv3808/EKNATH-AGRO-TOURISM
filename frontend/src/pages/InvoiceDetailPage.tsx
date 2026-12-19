import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import {
  ArrowLeft,
  CheckCircle2,
  FileDown,
  Home,
  MessageCircle,
  Printer,
} from "lucide-react";
import { apiFetch, downloadAuthenticatedFile, type Invoice } from "../lib/api";
import { LoadingSkeleton, PageHeader, PrimaryButton, SecondaryButton } from "../components/ui";
import { StatusBadge } from "../components/StatusBadge";
import { ApplyGSTPanel } from "../components/ApplyGSTPanel";
import { useAuth } from "../context/AuthContext";
import { InvoiceTemplate } from "../components/InvoiceTemplate";

export function InvoiceDetailPage() {
  const { id } = useParams();
  const [searchParams] = useSearchParams();
  const justCreated = searchParams.get("created") === "1";
  const langParam = searchParams.get("lang");
  const { t, i18n } = useTranslation();
  const [invoiceLang, setInvoiceLang] = useState<"en" | "mr">(
    langParam === "mr" || langParam === "en" ? langParam : i18n.language === "mr" ? "mr" : "en"
  );
  const isMr = invoiceLang === "mr";
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [cancelReason, setCancelReason] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [paying, setPaying] = useState(false);

  const { data: invoice, isLoading, isError, error: loadError } = useQuery({
    queryKey: ["invoice", id],
    queryFn: () => apiFetch<Invoice>(`/invoices/${id}/`),
  });

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ["invoice", id] });
    queryClient.invalidateQueries({ queryKey: ["invoices"] });
    queryClient.invalidateQueries({ queryKey: ["payments"] });
    queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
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

  const handleQuickPay = async (method: "CASH" | "UPI" | "BANK_TRANSFER" | "CARD") => {
    if (!invoice || paying || Number(invoice.balance_due) <= 0) return;
    setError("");
    setNotice("");
    setPaying(true);
    try {
      await apiFetch("/payments/", {
        method: "POST",
        body: JSON.stringify({
          customer: invoice.customer,
          booking: invoice.booking || null,
          payment_type: "FINAL",
          payment_method: method,
          amount: invoice.balance_due,
          allocations: [{ invoice: invoice.id, allocated_amount: invoice.balance_due }],
        }),
      });
      setNotice(t("easy.paymentRecorded"));
      refresh();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setPaying(false);
    }
  };

  const downloadPdf = async (lang: "en" | "mr") => {
    if (!invoice) return;
    setError("");
    try {
      const name = (invoice.invoice_number || invoice.draft_reference).replace(/\//g, "_");
      await downloadAuthenticatedFile(
        `/invoices/${invoice.id}/pdf/?lang=${lang}`,
        `${name}${lang === "mr" ? "_mr" : ""}.pdf`
      );
    } catch (err) {
      setError((err as Error).message);
    }
  };

  if (isLoading) {
    return <LoadingSkeleton cards={0} rows={6} />;
  }
  if (isError || !invoice) {
    return (
      <div className="space-y-4">
        <div role="alert" className="ds-card border-red-200 bg-red-50/70 p-4 text-sm text-red-700">
          {(loadError as Error)?.message || "Invoice not found."}
        </div>
        <Link to="/invoices">
          <SecondaryButton>
            <ArrowLeft className="h-4 w-4" /> {t("common.back")}
          </SecondaryButton>
        </Link>
      </div>
    );
  }

  const spokenText = isMr
    ? invoice.amount_in_words_mr || `${invoice.grand_total} रुपये`
    : invoice.amount_in_words || `${invoice.grand_total} rupees`;

  return (
    <div className="space-y-6">
      <div className="print:hidden">
        <PageHeader
          title={invoice.invoice_number || invoice.draft_reference}
          subtitle={`${invoice.invoice_type.replace(/_/g, " ")} • ${invoice.invoice_date}`}
          actions={
            <>
              <StatusBadge status={invoice.status} />
              <div className="inline-flex rounded-full border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-0.5 text-xs font-semibold">
                <button
                  type="button"
                  onClick={() => setInvoiceLang("en")}
                  className={`px-3 py-1 rounded-full transition ${
                    invoiceLang === "en" ? "bg-[var(--accent-primary)] text-white" : "text-[var(--text-secondary)]"
                  }`}
                >
                  EN
                </button>
                <button
                  type="button"
                  onClick={() => setInvoiceLang("mr")}
                  className={`px-3 py-1 rounded-full transition ${
                    invoiceLang === "mr" ? "bg-[var(--accent-primary)] text-white" : "text-[var(--text-secondary)]"
                  }`}
                >
                  मराठी
                </button>
              </div>
              {invoice.status === "DRAFT" && (
                <PrimaryButton onClick={handleIssue}>Issue Invoice</PrimaryButton>
              )}
              <SecondaryButton onClick={() => void downloadPdf(isMr ? "mr" : "en")}>
                <FileDown className="h-4 w-4" /> {isMr ? t("easy.downloadPdfMr") : t("easy.downloadPdf")}
              </SecondaryButton>
              <SecondaryButton onClick={() => void downloadPdf(isMr ? "en" : "mr")}>
                <FileDown className="h-4 w-4" /> {isMr ? "English PDF" : t("easy.downloadPdfMr")}
              </SecondaryButton>
              <SecondaryButton onClick={() => window.print()}>
                <Printer className="h-4 w-4" /> {t("common.print")}
              </SecondaryButton>
              <Link to="/invoices">
                <SecondaryButton>
                  <ArrowLeft className="h-4 w-4" /> {t("common.back")}
                </SecondaryButton>
              </Link>
            </>
          }
        />
      </div>

      {/* Post-Bill Action Panel (PDF p.2 Screen 4) */}
      {(justCreated || invoice.status !== "DRAFT") && (
        <section className="ds-card p-5 space-y-4 print:hidden max-w-[210mm] mx-auto border-[var(--accent-primary)]/30">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <div className="h-11 w-11 rounded-2xl bg-[var(--accent-soft)] text-[var(--accent-primary)] flex items-center justify-center">
                <CheckCircle2 className="h-6 w-6" />
              </div>
              <div>
                <p className="text-sm font-bold text-[var(--text-primary)]">
                  {justCreated ? t("easy.billCreated") : invoice.invoice_number}
                </p>
                <p className="text-xs text-[var(--text-secondary)]">{spokenText}</p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-2xl font-bold text-[var(--accent-primary)]">
                ₹{Number(invoice.grand_total).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
              </span>
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <button
              type="button"
              onClick={() => window.print()}
              className="rounded-2xl bg-[#1D4ED8] text-white p-3.5 flex flex-col items-center justify-center gap-1.5 font-bold text-sm hover:brightness-105 transition"
            >
              <Printer className="h-5 w-5" />
              {t("easy.printBill")}
            </button>
            <a
              href={invoice.whatsapp_share_url || "#"}
              target="_blank"
              rel="noopener noreferrer"
              className="rounded-2xl bg-[#15803D] text-white p-3.5 flex flex-col items-center justify-center gap-1.5 font-bold text-sm hover:brightness-105 transition"
            >
              <MessageCircle className="h-5 w-5" />
              {t("easy.whatsapp")}
            </a>
            <button
              type="button"
              onClick={() => void downloadPdf(isMr ? "mr" : "en")}
              className="rounded-2xl bg-[#D97706] text-white p-3.5 flex flex-col items-center justify-center gap-1.5 font-bold text-sm hover:brightness-105 transition"
            >
              <FileDown className="h-5 w-5" />
              {t("easy.downloadPdf")}
            </button>
            <Link
              to="/easy"
              className="rounded-2xl bg-[#475569] text-white p-3.5 flex flex-col items-center justify-center gap-1.5 font-bold text-sm hover:brightness-105 transition"
            >
              <Home className="h-5 w-5" />
              {t("app.home")}
            </Link>
          </div>

          {["ISSUED", "PARTIALLY_PAID"].includes(invoice.status) && Number(invoice.balance_due) > 0 && (
            <div className="pt-3 border-t border-[var(--border-subtle)] flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-semibold text-[var(--text-secondary)]">
                {t("easy.collectPayment")} (₹{invoice.balance_due}):
              </span>
              <div className="flex flex-wrap gap-2">
                {(["CASH", "UPI", "BANK_TRANSFER", "CARD"] as const).map((mode) => (
                  <button
                    key={mode}
                    type="button"
                    disabled={paying}
                    onClick={() => void handleQuickPay(mode)}
                    className="h-9 px-4 rounded-[var(--radius-pill)] border border-[var(--accent-primary)]/40 bg-[var(--accent-soft)]/50 text-xs font-bold text-[var(--accent-primary)] hover:bg-[var(--accent-primary)] hover:text-white transition"
                  >
                    {mode === "CASH"
                      ? t("easy.cashMode")
                      : mode === "UPI"
                      ? t("easy.upiMode")
                      : mode === "BANK_TRANSFER"
                      ? t("easy.bankMode")
                      : t("easy.cardMode")}
                  </button>
                ))}
              </div>
            </div>
          )}
        </section>
      )}

      {notice && (
        <div role="status" className="ds-card border-green-200 bg-green-50/70 p-4 text-sm text-green-800 print:hidden max-w-[210mm] mx-auto">
          {notice}
        </div>
      )}

      {error && (
        <div className="ds-card border-red-200 bg-red-50/70 p-4 text-sm text-red-700 print:hidden">
          {error}
        </div>
      )}

      <InvoiceTemplate invoice={invoice} config={invoice.template_config} lang={invoiceLang} />

      {invoice.gst_adjustment_notes?.map((note) => (
        <p key={note.id} className="ds-card p-3 text-sm print:hidden">
          GST adjustment{" "}
          <Link className="underline" to={`/invoices/${note.id}`}>
            {note.invoice_number}
          </Link>{" "}
          · ₹{note.grand_total}
        </p>
      ))}
      {invoice.invoice_type === "DEBIT_NOTE" && invoice.parent_invoice && (
        <p className="text-sm print:hidden">
          <Link className="underline" to={`/invoices/${invoice.parent_invoice}`}>
            View original invoice
          </Link>
        </p>
      )}

      {["SUPER_ADMIN", "ADMIN", "MANAGER"].includes(user?.role_code || "") &&
        invoice.invoice_type === "TAX_INVOICE" &&
        ["ISSUED", "PARTIALLY_PAID", "PAID"].includes(invoice.status) &&
        invoice.gst_adjustment_available && (
          <ApplyGSTPanel invoiceId={invoice.id} initialState={invoice.place_of_supply_state_code} />
        )}

      {invoice.status === "ISSUED" && ["SUPER_ADMIN", "ADMIN", "MANAGER"].includes(user?.role_code || "") && (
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

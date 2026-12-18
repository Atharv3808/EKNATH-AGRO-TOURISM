import { Image as ImageIcon } from "lucide-react";
import type { Invoice, InvoiceTemplateConfig } from "../lib/api";

export const DEFAULT_TEMPLATE_CONFIG: InvoiceTemplateConfig = {
  logo_url: null,
  signature_image_url: null,
  business_name_mr: "एकनाथ ॲग्रो टुरिजम, लोणंद",
  business_name_en: "EKNATH AGRO TOURISM, LONAND",
  legal_entity_name: "SHELKE UDAYOG SAMUHA LONAND",
  gstin: "27ADGFS3125H1Z4",
  pan_number: "ADGFS3125H",
  address: "लोणंद, (खंडाळा नाका) ता. खंडाळा, जि. सातारा – 415521.",
  mobile: "8689800199",
  email: "",
  bank_name: "State Bank of India, Lonand",
  bank_account_name: "Shelke Udyog Samuh, Lonand",
  bank_account_number: "",
  bank_ifsc: "",
  footer_text:
    "एकनाथ ॲग्रो टुरिजम, लोणंद\nGST नोंदणीकृत संस्था\nशेळके उद्योग समूह, लोणंद",
  authorized_signatory_label: "अधिकृत स्वाक्षरी / Authorised Signatory",
  terms_and_conditions: "",
  header_layout: "classic_split",
  logo_size: "md",
  logo_alignment: "left",
  business_name_alignment: "center",
  invoice_title: "TAX INVOICE / कर बीजक",
  primary_color: "#7F1D1D",
  table_header_style: "solid",
  font_size: "md",
  page_margin: "normal",
  border_style: "classic",
  signature_position: "right",
  show_logo: true,
  show_marathi_name: true,
  show_customer_gstin: true,
  show_customer_address: true,
  show_bank_details: true,
  show_payment_details: true,
  show_payment_summary: true,
  show_amount_in_words: true,
  show_authorized_signature: true,
  show_terms_and_conditions: false,
  show_sac_code: true,
  use_bilingual_table_headers: true,
};

function formatINR(value: string | number | undefined | null): string {
  const num = Number(value ?? 0);
  if (Number.isNaN(num)) return "0.00";
  return num.toLocaleString("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

function formatDateDDMMYYYY(isoDate: string): string {
  const parts = (isoDate || "").split("-");
  if (parts.length === 3) return `${parts[2]}/${parts[1]}/${parts[0]}`;
  return isoDate;
}

interface Props {
  invoice: Invoice;
  config?: Partial<InvoiceTemplateConfig> | null;
  compactPreview?: boolean;
}

export function InvoiceTemplate({ invoice, config, compactPreview = false }: Props) {
  const cfg: InvoiceTemplateConfig = { ...DEFAULT_TEMPLATE_CONFIG, ...(config || {}) };
  const accent = cfg.primary_color || "#7F1D1D";
  const borderClass =
    cfg.border_style === "classic" ? "border-[#D1D5DB]" : "border-[#ECEEF2]";
  const marginClass =
    cfg.page_margin === "compact"
      ? "p-4 sm:p-6"
      : cfg.page_margin === "relaxed"
      ? "p-8 sm:p-12"
      : "p-6 sm:p-9";
  const fontSizeClass =
    cfg.font_size === "sm"
      ? "text-xs"
      : cfg.font_size === "lg"
      ? "text-sm sm:text-[15px]"
      : "text-xs sm:text-sm";
  const logoHeight =
    cfg.logo_size === "sm" ? "h-12" : cfg.logo_size === "lg" ? "h-20" : "h-16";

  const alignClass =
    cfg.business_name_alignment === "left"
      ? "text-left"
      : cfg.business_name_alignment === "right"
      ? "text-right"
      : "text-center";

  const titleHeading =
    invoice.invoice_type === "CREDIT_NOTE"
      ? "CREDIT NOTE / जमा चिठ्ठी"
      : invoice.invoice_type === "DEBIT_NOTE"
      ? "DEBIT NOTE / नावे चिठ्ठी"
      : cfg.invoice_title || "TAX INVOICE / कर बीजक";

  const settled = Number(invoice.advance_received || 0) + Number(invoice.paid_amount || 0);

  const LogoBlock = cfg.show_logo ? (
    <div
      className={`shrink-0 flex items-center ${
        cfg.logo_alignment === "center"
          ? "justify-center"
          : cfg.logo_alignment === "right"
          ? "justify-end"
          : "justify-start"
      }`}
    >
      {cfg.logo_url ? (
        <img
          src={cfg.logo_url}
          alt={cfg.business_name_en}
          className={`${logoHeight} w-auto object-contain`}
        />
      ) : (
        <div
          className={`${logoHeight} w-24 rounded-xl border border-dashed ${borderClass} bg-[#F9FAFB] flex flex-col items-center justify-center text-[#6B7280] px-2`}
        >
          <ImageIcon className="h-4 w-4 mb-0.5 opacity-60" />
          <span className="text-[10px]">Logo</span>
        </div>
      )}
    </div>
  ) : null;

  return (
    <article
      className={`bg-white text-[#111827] border ${borderClass} ${
        compactPreview ? "rounded-2xl shadow-sm" : "rounded-[22px] max-w-[210mm] mx-auto"
      } ${marginClass} ${fontSizeClass} space-y-5 print:shadow-none print:border print:rounded-none print:max-w-full print:p-6`}
    >
      {/* 1. Business Header */}
      <header className="pb-4 border-b-2" style={{ borderColor: accent }}>
        {cfg.header_layout === "centered" ? (
          <div className="space-y-2">
            {LogoBlock}
            <div className={alignClass}>
              {cfg.show_marathi_name && cfg.business_name_mr && (
                <p className="text-base sm:text-lg font-bold text-[#111827]">
                  {cfg.business_name_mr}
                </p>
              )}
              <h2
                className="text-lg sm:text-2xl font-bold tracking-wide"
                style={{ color: accent }}
              >
                {cfg.business_name_en}
              </h2>
              <p className="text-xs font-semibold text-[#111827] mt-0.5">
                {cfg.legal_entity_name}
              </p>
              <p className="text-xs text-[#6B7280] mt-0.5">{cfg.address}</p>
              <p className="text-xs text-[#6B7280]">
                Mobile: {cfg.mobile}
                {cfg.email ? ` • ${cfg.email}` : ""}
              </p>
            </div>
          </div>
        ) : (
          <div
            className={`flex flex-col sm:flex-row items-center gap-4 ${
              cfg.logo_alignment === "right" ? "sm:flex-row-reverse" : ""
            }`}
          >
            {LogoBlock}
            <div className={`flex-1 min-w-0 ${alignClass}`}>
              {cfg.show_marathi_name && cfg.business_name_mr && (
                <p className="text-base sm:text-lg font-bold text-[#111827]">
                  {cfg.business_name_mr}
                </p>
              )}
              <h2
                className="text-lg sm:text-2xl font-bold tracking-wide"
                style={{ color: accent }}
              >
                {cfg.business_name_en}
              </h2>
              <p className="text-xs font-semibold text-[#111827] mt-0.5">
                {cfg.legal_entity_name}
              </p>
              <p className="text-xs text-[#6B7280] mt-0.5">{cfg.address}</p>
              <p className="text-xs text-[#6B7280]">
                Mobile: {cfg.mobile}
                {cfg.email ? ` • ${cfg.email}` : ""}
              </p>
            </div>
          </div>
        )}
      </header>

      {/* 2. Prominent Centered Banner Title */}
      <div className="flex items-center justify-center gap-3">
        <div className="h-[1px] flex-1" style={{ backgroundColor: accent, opacity: 0.35 }} />
        <div
          className="px-6 py-1.5 rounded-full text-white font-bold tracking-wider text-xs sm:text-sm text-center"
          style={{ backgroundColor: accent }}
        >
          {titleHeading}
        </div>
        <div className="h-[1px] flex-1" style={{ backgroundColor: accent, opacity: 0.35 }} />
      </div>

      {/* 3. Customer & Invoice Metadata + GSTIN Bar */}
      <div className="space-y-2.5">
        <div className="grid grid-cols-1 sm:grid-cols-12 gap-3">
          <div className="sm:col-span-7 space-y-1">
            <p>
              <span className="font-semibold">Customer Name :</span>{" "}
              <span className="font-bold">{invoice.customer_name}</span>
            </p>
            {cfg.show_customer_address && (
              <p className="text-[#111827]">
                <span className="font-semibold">Address :</span>{" "}
                {invoice.customer_address || "-"}
              </p>
            )}
            {invoice.customer_mobile && (
              <p className="text-[#6B7280]">
                <span className="font-semibold text-[#111827]">Mobile :</span>{" "}
                {invoice.customer_mobile}
              </p>
            )}
          </div>
          <div
            className={`sm:col-span-5 sm:border-l ${borderClass} sm:pl-4 space-y-1`}
          >
            <p>
              <span className="font-semibold">Invoice No. :</span>{" "}
              <span className="font-bold">
                {invoice.invoice_number || invoice.draft_reference}
              </span>
            </p>
            <p>
              <span className="font-semibold">Invoice Date :</span>{" "}
              {formatDateDDMMYYYY(invoice.invoice_date)}
            </p>
            <p>
              <span className="font-semibold">Place of Supply :</span>{" "}
              {invoice.place_of_supply_state} ({invoice.place_of_supply_state_code})
            </p>
          </div>
        </div>

        <div
          className={`grid grid-cols-1 ${
            cfg.show_customer_gstin ? "sm:grid-cols-12" : ""
          } rounded-lg border ${borderClass} bg-[#FFFBF5] text-xs`}
        >
          <div
            className={`${
              cfg.show_customer_gstin ? `sm:col-span-7 sm:border-r ${borderClass}` : ""
            } px-3 py-1.5`}
          >
            <span className="font-semibold">Our GSTIN :</span> {cfg.gstin}
            {cfg.pan_number && (
              <>
                {" "}
                <span className="text-[#6B7280] mx-1.5">|</span>{" "}
                <span className="font-semibold">PAN No. :</span> {cfg.pan_number}
              </>
            )}
          </div>
          {cfg.show_customer_gstin && (
            <div className="sm:col-span-5 px-3 py-1.5">
              <span className="font-semibold">Customer GSTIN :</span>{" "}
              {invoice.customer_gstin || "Unregistered"}
            </div>
          )}
        </div>
      </div>

      {/* 4. Items Table */}
      <div className="overflow-x-auto">
        <table
          className="w-full text-left border-collapse border"
          style={{ borderColor: accent }}
        >
          <thead>
            <tr
              style={{
                backgroundColor:
                  cfg.table_header_style === "solid" ? accent : "#FFFBF5",
                color: cfg.table_header_style === "solid" ? "#FFFFFF" : "#111827",
              }}
            >
              <th className={`py-2 px-2.5 text-center border ${borderClass} w-14`}>
                {cfg.use_bilingual_table_headers ? "अ.क्र." : "Sr. No."}
              </th>
              <th className={`py-2 px-2.5 border ${borderClass}`}>
                {cfg.use_bilingual_table_headers ? "सेवेचा तपशील" : "Description"}
              </th>
              <th className={`py-2 px-2.5 text-right border ${borderClass} w-16`}>
                {cfg.use_bilingual_table_headers ? "प्रमाण" : "Qty"}
              </th>
              <th className={`py-2 px-2.5 text-right border ${borderClass} w-24`}>
                {cfg.use_bilingual_table_headers ? "दर ₹" : "Rate ₹"}
              </th>
              <th className={`py-2 px-2.5 text-right border ${borderClass} w-28`}>
                {cfg.use_bilingual_table_headers ? "करासह रक्कम ₹" : "Total incl. GST ₹"}
              </th>
            </tr>
          </thead>
          <tbody>
            {invoice.items.map((it, idx) => (
              <tr key={it.id || idx} className={`border-b ${borderClass}`}>
                <td className={`py-2 px-2.5 text-center border-r ${borderClass}`}>
                  {idx + 1}
                </td>
                <td className={`py-2 px-2.5 border-r ${borderClass}`}>
                  <div className="font-medium text-[#111827]">{it.description}</div>
                  <div className="text-[11px] text-[#6B7280]">
                    {cfg.show_sac_code && it.sac_code ? `SAC: ${it.sac_code} • ` : ""}
                    GST: {it.gst_rate}%
                  </div>
                  <div className="text-[11px] text-[#6B7280]">
                    {Number(it.igst_amount || 0) > 0
                      ? `IGST ₹${formatINR(it.igst_amount || "0")}`
                      : `CGST ₹${formatINR(it.cgst_amount || "0")} · SGST ₹${formatINR(it.sgst_amount || "0")}`}
                  </div>
                </td>
                <td className={`py-2 px-2.5 text-right border-r ${borderClass}`}>
                  {it.quantity}
                </td>
                <td className={`py-2 px-2.5 text-right border-r ${borderClass}`}>
                  ₹{formatINR(it.unit_price)}
                </td>
                <td className="py-2 px-2.5 text-right font-medium">
                  ₹{formatINR(it.line_total || it.taxable_value)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* 5. Lower Two-Column Summary */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 items-start">
        {/* Left: Bank Details + Payment Summary */}
        <div className="space-y-3">
          {cfg.show_bank_details && (
            <div className={`rounded-xl border ${borderClass} bg-[#FFFBF5] p-3.5 text-xs space-y-1`}>
              <p className="font-bold" style={{ color: accent }}>
                Bank Details :
              </p>
              <p>
                <span className="font-semibold">Bank :</span> {cfg.bank_name || "-"}
              </p>
              <p>
                <span className="font-semibold">Account Name :</span>{" "}
                {cfg.bank_account_name || "-"}
              </p>
              <p>
                <span className="font-semibold">Current A/c No. :</span>{" "}
                <span className="font-bold" style={{ color: accent }}>
                  {cfg.bank_account_number || "-"}
                </span>
              </p>
              <p>
                <span className="font-semibold">IFSC :</span> {cfg.bank_ifsc || "-"}
              </p>
            </div>
          )}

          {cfg.show_payment_summary && (
            <div
              className="rounded-xl border overflow-hidden text-xs"
              style={{ borderColor: accent }}
            >
              <div
                className="px-3.5 py-1.5 font-bold text-white"
                style={{ backgroundColor: accent }}
              >
                Payment Summary
              </div>
              <div className="divide-y divide-[#ECEEF2]">
                <div className="px-3.5 py-1.5 flex justify-between">
                  <span>Total Bill Amount</span>
                  <span className="font-semibold">₹ {formatINR(invoice.grand_total)}</span>
                </div>
                <div className="px-3.5 py-1.5 flex justify-between">
                  <span>Advance / Paid</span>
                  <span className="font-semibold">₹ {formatINR(settled)}</span>
                </div>
              </div>
              <div
                className="px-3.5 py-2 font-bold text-white flex justify-between"
                style={{ backgroundColor: accent }}
              >
                <span>Balance Amount Due</span>
                <span>₹ {formatINR(invoice.balance_due)}</span>
              </div>
            </div>
          )}
        </div>

        {/* Right: GST Breakdown + Amount in Words */}
        <div className="space-y-3">
          <div className={`rounded-xl border ${borderClass} overflow-hidden text-xs`}>
            <div className="divide-y divide-[#ECEEF2]">
              <div className="px-3.5 py-1.5 flex justify-between">
                <span>Taxable Amount</span>
                <span className="font-semibold">₹ {formatINR(invoice.taxable_amount)}</span>
              </div>
              <div className="px-3.5 py-1.5 flex justify-between">
                <span>CGST</span>
                <span className="font-semibold">₹ {formatINR(invoice.cgst_amount)}</span>
              </div>
              <div className="px-3.5 py-1.5 flex justify-between">
                <span>SGST</span>
                <span className="font-semibold">₹ {formatINR(invoice.sgst_amount)}</span>
              </div>
              <div className="px-3.5 py-1.5 flex justify-between">
                <span>IGST</span>
                <span className="font-semibold">₹ {formatINR(invoice.igst_amount)}</span>
              </div>
            </div>
            <div
              className="px-3.5 py-2 font-bold text-white flex justify-between text-sm"
              style={{ backgroundColor: accent }}
            >
              <span>Grand Total</span>
              <span>₹ {formatINR(invoice.grand_total)}</span>
            </div>
          </div>

          {cfg.show_amount_in_words && (
            <div className={`rounded-xl border ${borderClass} bg-[#F9FAFB] p-3 text-xs`}>
              <p className="font-semibold text-[#111827]">Amount in Words :</p>
              <p className="italic font-medium mt-0.5" style={{ color: accent }}>
                {invoice.amount_in_words || "-"}
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Payment Mode & Terms */}
      {cfg.show_payment_details && (
        <p className="text-xs">
          <span className="font-semibold">Payment Mode :</span>{" "}
          {invoice.payment_mode_summary || "Cash / UPI / Bank"}
        </p>
      )}

      {cfg.show_terms_and_conditions &&
        (invoice.terms_and_conditions || cfg.terms_and_conditions) && (
          <p className="text-[11px] text-[#6B7280]">
            <span className="font-semibold text-[#111827]">Terms &amp; Conditions: </span>
            {invoice.terms_and_conditions || cfg.terms_and_conditions}
          </p>
        )}

      {/* 6. Footer & Authorized Signature */}
      <footer
        className={`pt-4 border-t ${borderClass} flex flex-col sm:flex-row sm:items-end justify-between gap-4 text-xs ${
          cfg.signature_position === "left" ? "sm:flex-row-reverse" : ""
        }`}
      >
        <div className="space-y-0.5 whitespace-pre-line text-[#111827]">
          {cfg.footer_text}
        </div>

        {cfg.show_authorized_signature && (
          <div
            className={`space-y-1.5 ${
              cfg.signature_position === "right" ? "sm:text-right" : "sm:text-left"
            }`}
          >
            <p className="font-semibold">For {cfg.business_name_en}</p>
            {cfg.signature_image_url ? (
              <img
                src={cfg.signature_image_url}
                alt="Authorized Signature"
                className={`h-12 w-auto object-contain ${
                  cfg.signature_position === "right" ? "sm:ml-auto" : ""
                }`}
              />
            ) : (
              <div className="h-10" />
            )}
            <p className="font-semibold border-t border-[#111827] inline-block pt-1 px-2">
              {cfg.authorized_signatory_label}
            </p>
          </div>
        )}
      </footer>
    </article>
  );
}

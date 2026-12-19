import { MapPin, Mail, Phone } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { Invoice, InvoiceTemplateConfig } from "../lib/api";

const SLATE = "#333C48";
const SLATE_DARK = "#262E38";
const GOLD = "#F5B841";
const BORDER = "#3D4652";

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
  business_name_alignment: "left",
  invoice_title: "INVOICE",
  primary_color: SLATE,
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
  use_bilingual_table_headers: false,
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
  if (parts.length === 3) return `${parts[2]} / ${parts[1]} / ${parts[0]}`;
  return isoDate;
}

function TopRightArc() {
  return (
    <svg
      viewBox="0 0 240 125"
      className="w-40 sm:w-56 h-auto pointer-events-none select-none shrink-0"
      aria-hidden="true"
    >
      {/* Background gold sweeping arc */}
      <circle cx="170" cy="-12" r="102" fill={GOLD} />
      {/* Left main dark slate arc with white ring */}
      <circle cx="122" cy="-24" r="95" fill={SLATE} stroke="#FFFFFF" strokeWidth="4" />
      {/* Bottom-right gold peeking arc */}
      <circle cx="215" cy="18" r="80" fill={GOLD} stroke="#FFFFFF" strokeWidth="4" />
      {/* Right outer dark slate arc */}
      <circle cx="222" cy="-10" r="86" fill={SLATE_DARK} stroke="#FFFFFF" strokeWidth="4" />
    </svg>
  );
}

function BottomLeftArc() {
  return (
    <svg
      viewBox="0 0 240 125"
      className="w-40 sm:w-56 h-auto pointer-events-none select-none shrink-0"
      aria-hidden="true"
    >
      {/* Background gold peeking top arc */}
      <circle cx="62" cy="122" r="110" fill={GOLD} />
      {/* Main sweeping dark slate arc */}
      <circle cx="105" cy="138" r="100" fill={SLATE} stroke="#FFFFFF" strokeWidth="4" />
      {/* Far-left darker slate quarter */}
      <circle cx="6" cy="125" r="78" fill={SLATE_DARK} stroke="#FFFFFF" strokeWidth="4" />
      {/* Foreground warm gold half-circle */}
      <circle cx="128" cy="148" r="64" fill={GOLD} stroke="#FFFFFF" strokeWidth="4" />
    </svg>
  );
}

interface Props {
  invoice: Invoice;
  config?: Partial<InvoiceTemplateConfig> | null;
  compactPreview?: boolean;
  lang?: "en" | "mr";
}

export function InvoiceTemplate({ invoice, config, compactPreview = false, lang }: Props) {
  const { i18n } = useTranslation();
  const isMr = lang ? lang === "mr" : i18n.language === "mr";
  const cfg: InvoiceTemplateConfig = { ...DEFAULT_TEMPLATE_CONFIG, ...(config || {}) };

  const fontSizeClass =
    cfg.font_size === "sm"
      ? "text-[11px]"
      : cfg.font_size === "lg"
      ? "text-sm"
      : "text-xs sm:text-[13px]";
  const logoHeight =
    cfg.logo_size === "sm" ? "h-10" : cfg.logo_size === "lg" ? "h-16" : "h-12";

  const titleHeading =
    invoice.invoice_type === "CREDIT_NOTE"
      ? isMr
        ? "जमा चिठ्ठी"
        : "CREDIT NOTE"
      : invoice.invoice_type === "DEBIT_NOTE"
      ? isMr
        ? "नावे चिठ्ठी"
        : "DEBIT NOTE"
      : isMr
      ? "कर बीजक"
      : "INVOICE";

  const settled = Number(invoice.advance_received || 0) + Number(invoice.paid_amount || 0);
  const fillerRowCount = compactPreview ? 0 : Math.max(0, 6 - invoice.items.length);
  const hasIgst = Number(invoice.igst_amount || 0) > 0;
  const hasRoundOff = Number(invoice.round_off_amount || 0) !== 0;

  return (
    <article
      style={{
        WebkitPrintColorAdjust: "exact",
        printColorAdjust: "exact",
      }}
      className={`relative bg-white text-[#262E38] overflow-hidden border border-[#E2E8F0] ${
        compactPreview
          ? "rounded-xl shadow-sm"
          : "rounded-sm shadow-md max-w-[210mm] mx-auto"
      } flex flex-col justify-between ${fontSizeClass} print:shadow-none print:border-0 print:rounded-none print:max-w-full`}
    >
      {/* Top thin gold bar */}
      <div className="h-3 w-full shrink-0" style={{ backgroundColor: GOLD }} />

      {/* Decorative top-right layered arcs */}
      <div className="absolute top-3 right-0 z-0 leading-none">
        <TopRightArc />
      </div>

      {/* Main Content Body */}
      <div className={`relative z-10 flex-1 ${compactPreview ? "px-5 pt-6 pb-4" : "px-7 sm:px-11 pt-9 pb-6"} space-y-6`}>
        {/* 1. Brand Header (Left) */}
        <header className="flex items-start justify-between gap-4 pr-20 sm:pr-44">
          <div className="flex items-center gap-3.5 min-w-0">
            {cfg.show_logo &&
              (cfg.logo_url ? (
                <img
                  src={cfg.logo_url}
                  alt={cfg.business_name_en}
                  className={`${logoHeight} w-auto object-contain shrink-0`}
                />
              ) : (
                <div
                  className="h-11 w-11 rounded-xl rotate-45 flex items-center justify-center shrink-0 border-2"
                  style={{ borderColor: SLATE, backgroundColor: "#FFFFFF" }}
                  aria-hidden="true"
                >
                  <span
                    className="-rotate-45 font-extrabold text-sm tracking-tight"
                    style={{ color: SLATE }}
                  >
                    EA
                  </span>
                </div>
              ))}
            <div className="min-w-0">
              <h2
                className="text-lg sm:text-[22px] font-bold tracking-tight leading-tight"
                style={{ color: SLATE }}
              >
                {cfg.business_name_en || "Eknath Agro Tourism"}
              </h2>
              {cfg.show_marathi_name && cfg.business_name_mr && (
                <p className="text-xs sm:text-sm font-semibold text-[#475569] leading-snug">
                  {cfg.business_name_mr}
                </p>
              )}
              {cfg.legal_entity_name && (
                <p className="text-[10px] uppercase tracking-[0.14em] text-[#64748B] font-medium mt-0.5">
                  {cfg.legal_entity_name}
                </p>
              )}
            </div>
          </div>
        </header>

        {/* 2. Invoice To (Left) & INVOICE Title + Meta (Right) */}
        <section className="grid grid-cols-1 sm:grid-cols-12 gap-5 items-end pt-2">
          <div className="sm:col-span-7 space-y-1">
            <p className="text-xs font-semibold text-[#333C48]">
              {isMr ? "ग्राहक :" : "Invoice to:"}
            </p>
            <p className="text-base sm:text-lg font-bold text-[#262E38] leading-snug">
              {invoice.customer_name}
            </p>
            {cfg.show_customer_address && invoice.customer_address && (
              <p className="text-xs text-[#64748B] leading-relaxed whitespace-pre-line">
                {invoice.customer_address}
              </p>
            )}
            {invoice.customer_mobile && (
              <p className="text-xs text-[#475569]">
                <span className="font-semibold">{isMr ? "मोबाईल:" : "Phone:"}</span>{" "}
                {invoice.customer_mobile}
              </p>
            )}
            {cfg.show_customer_gstin && invoice.customer_gstin && (
              <p className="text-xs text-[#475569]">
                <span className="font-semibold">
                  {isMr ? "ग्राहक GSTIN:" : "Customer GSTIN:"}
                </span>{" "}
                <span className="font-mono">{invoice.customer_gstin}</span>
              </p>
            )}
          </div>

          <div className="sm:col-span-5 sm:text-right space-y-2">
            <h1
              className="text-3xl sm:text-[38px] font-light tracking-[0.06em] leading-none"
              style={{ color: SLATE }}
            >
              {titleHeading}
            </h1>
            <div className="inline-grid grid-cols-[auto_auto] gap-x-5 gap-y-0.5 text-xs text-left sm:ml-auto pt-1">
              <span className="font-bold text-[#262E38]">
                {isMr ? "बिल क्र." : "Invoice #"}
              </span>
              <span className="text-[#262E38] font-medium text-right">
                {invoice.invoice_number || invoice.draft_reference}
              </span>
              <span className="font-bold text-[#262E38]">
                {isMr ? "दिनांक" : "Date"}
              </span>
              <span className="text-[#262E38] text-right">
                {formatDateDDMMYYYY(invoice.invoice_date)}
              </span>
              <span className="font-bold text-[#262E38]">
                {isMr ? "पुरवठा राज्य" : "Place of Supply"}
              </span>
              <span className="text-[#475569] text-right">
                {invoice.place_of_supply_state} ({invoice.place_of_supply_state_code})
              </span>
              {cfg.gstin?.trim() && (
                <>
                  <span className="font-bold text-[#262E38]">GSTIN</span>
                  <span className="font-mono text-[#475569] text-right">{cfg.gstin}</span>
                </>
              )}
              {cfg.pan_number?.trim() && (
                <>
                  <span className="font-bold text-[#262E38]">PAN</span>
                  <span className="font-mono text-[#475569] text-right">{cfg.pan_number}</span>
                </>
              )}
            </div>
          </div>
        </section>

        {/* 3. Items Table + Attached Totals Grid */}
        <section className="overflow-x-auto">
          <table className="w-full border-collapse table-fixed">
            <colgroup>
              <col className="w-[8%]" />
              <col className="w-[44%]" />
              <col className="w-[10%]" />
              <col className="w-[19%]" />
              <col className="w-[19%]" />
            </colgroup>
            <thead>
              <tr style={{ backgroundColor: SLATE, color: "#FFFFFF" }}>
                <th
                  className="py-2.5 px-2 text-center font-semibold border"
                  style={{ borderColor: SLATE }}
                >
                  {isMr ? "क्र." : "No"}
                </th>
                <th
                  className="py-2.5 px-3 text-left font-semibold border"
                  style={{ borderColor: SLATE }}
                >
                  {isMr ? "सेवेचा तपशील" : "Item Description"}
                </th>
                <th
                  className="py-2.5 px-2 text-center font-semibold border"
                  style={{ borderColor: SLATE }}
                >
                  {isMr ? "प्रमाण" : "Qty"}
                </th>
                <th
                  className="py-2.5 px-3 text-right font-semibold border"
                  style={{ borderColor: SLATE }}
                >
                  {isMr ? "दर" : "Price"}
                </th>
                <th
                  className="py-2.5 px-3 text-right font-semibold border"
                  style={{ borderColor: SLATE }}
                >
                  {isMr ? "एकूण" : "Total"}
                </th>
              </tr>
            </thead>
            <tbody>
              {invoice.items.map((it, idx) => (
                <tr key={it.id || idx}>
                  <td
                    className="py-2 px-2 text-center align-top border font-medium"
                    style={{ borderColor: BORDER }}
                  >
                    {idx + 1}
                  </td>
                  <td
                    className="py-2 px-3 align-top border"
                    style={{ borderColor: BORDER }}
                  >
                    <p className="font-semibold text-[#262E38] leading-snug">
                      {it.description}
                    </p>
                    <p className="text-[10px] text-[#64748B] mt-0.5 leading-snug">
                      {cfg.show_sac_code && it.sac_code ? `SAC ${it.sac_code} · ` : ""}
                      GST {it.gst_rate}% ·{" "}
                      {Number(it.igst_amount || 0) > 0
                        ? `Taxable ₹${formatINR(it.taxable_value)} · IGST ₹${formatINR(it.igst_amount)}`
                        : `Taxable ₹${formatINR(it.taxable_value)} · CGST ₹${formatINR(it.cgst_amount)} · SGST ₹${formatINR(it.sgst_amount)}`}
                    </p>
                  </td>
                  <td
                    className="py-2 px-2 text-center align-top border"
                    style={{ borderColor: BORDER }}
                  >
                    {Number(it.quantity) % 1 === 0
                      ? Number(it.quantity).toFixed(0)
                      : it.quantity}
                  </td>
                  <td
                    className="py-2 px-3 text-right align-top border whitespace-nowrap"
                    style={{ borderColor: BORDER }}
                  >
                    ₹{formatINR(it.unit_price)}
                  </td>
                  <td
                    className="py-2 px-3 text-right align-top border font-semibold whitespace-nowrap"
                    style={{ borderColor: BORDER }}
                  >
                    ₹{formatINR(it.line_total || it.taxable_value)}
                  </td>
                </tr>
              ))}

              {/* Subtle blank grid rows for balanced invoice proportions */}
              {Array.from({ length: fillerRowCount }).map((_, idx) => (
                <tr key={`empty-${idx}`} className="h-7">
                  <td className="border" style={{ borderColor: BORDER }} />
                  <td className="border" style={{ borderColor: BORDER }} />
                  <td className="border" style={{ borderColor: BORDER }} />
                  <td className="border" style={{ borderColor: BORDER }} />
                  <td className="border" style={{ borderColor: BORDER }} />
                </tr>
              ))}

              {/* Summary rows attached directly beneath Price & Total columns */}
              <tr>
                <td colSpan={3} rowSpan={5 + (hasIgst ? 1 : 0) + (hasRoundOff ? 1 : 0)} className="align-top pt-4 pr-5">
                  {/* Left: Payment Info, Amount in Words & Summary */}
                  <div className="space-y-3 text-xs">
                    {cfg.show_bank_details && (cfg.bank_account_number || cfg.bank_name || cfg.bank_ifsc) && (
                      <div className="space-y-0.5">
                        <p className="font-bold text-sm" style={{ color: SLATE }}>
                          {isMr ? "पेमेंट माहिती :" : "Payment Info:"}
                        </p>
                        {cfg.bank_account_number && (
                          <p className="text-[#475569]">
                            <span className="font-semibold text-[#262E38]">Account #:</span>{" "}
                            {cfg.bank_account_number}
                          </p>
                        )}
                        {cfg.bank_account_name && (
                          <p className="text-[#475569]">
                            <span className="font-semibold text-[#262E38]">A/C Name:</span>{" "}
                            {cfg.bank_account_name}
                          </p>
                        )}
                        {cfg.bank_name && (
                          <p className="text-[#475569]">
                            <span className="font-semibold text-[#262E38]">Bank:</span>{" "}
                            {cfg.bank_name}
                          </p>
                        )}
                        {cfg.bank_ifsc && (
                          <p className="text-[#475569]">
                            <span className="font-semibold text-[#262E38]">IFSC:</span>{" "}
                            <span className="font-mono">{cfg.bank_ifsc}</span>
                          </p>
                        )}
                      </div>
                    )}

                    {cfg.show_payment_summary && (
                      <div className="space-y-0.5 text-[#475569]">
                        <p>
                          <span className="font-semibold text-[#262E38]">
                            {isMr ? "आगाऊ / जमा :" : "Advance / Paid:"}
                          </span>{" "}
                          ₹{formatINR(settled)}
                        </p>
                        <p>
                          <span className="font-semibold text-[#262E38]">
                            {isMr ? "बाकी रक्कम :" : "Balance Due:"}
                          </span>{" "}
                          <span className="font-bold" style={{ color: SLATE }}>
                            ₹{formatINR(invoice.balance_due)}
                          </span>
                        </p>
                        {cfg.show_payment_details && invoice.payment_mode_summary && (
                          <p>
                            <span className="font-semibold text-[#262E38]">
                              {isMr ? "पेमेंट प्रकार :" : "Mode:"}
                            </span>{" "}
                            {invoice.payment_mode_summary}
                          </p>
                        )}
                      </div>
                    )}

                    {cfg.show_amount_in_words && (
                      <div className="pt-1 border-t border-[#E2E8F0]">
                        <p className="font-semibold text-[#262E38]">
                          {isMr ? "रक्कम अक्षरी :" : "Amount in Words:"}
                        </p>
                        <p className="italic text-[#475569]">
                          {isMr
                            ? invoice.amount_in_words_mr || invoice.amount_in_words || "-"
                            : invoice.amount_in_words || "-"}
                        </p>
                      </div>
                    )}
                  </div>
                </td>
                <td
                  className="py-1.5 px-3 text-center font-semibold text-white border"
                  style={{ backgroundColor: SLATE, borderColor: BORDER }}
                >
                  {isMr ? "करपात्र" : "Sub Total"}
                </td>
                <td
                  className="py-1.5 px-3 text-right font-medium border whitespace-nowrap"
                  style={{ borderColor: BORDER }}
                >
                  ₹{formatINR(invoice.taxable_amount)}
                </td>
              </tr>
              <tr>
                <td
                  className="py-1.5 px-3 text-center font-semibold text-white border"
                  style={{ backgroundColor: SLATE, borderColor: BORDER }}
                >
                  CGST
                </td>
                <td
                  className="py-1.5 px-3 text-right border whitespace-nowrap"
                  style={{ borderColor: BORDER }}
                >
                  ₹{formatINR(invoice.cgst_amount)}
                </td>
              </tr>
              <tr>
                <td
                  className="py-1.5 px-3 text-center font-semibold text-white border"
                  style={{ backgroundColor: SLATE, borderColor: BORDER }}
                >
                  SGST
                </td>
                <td
                  className="py-1.5 px-3 text-right border whitespace-nowrap"
                  style={{ borderColor: BORDER }}
                >
                  ₹{formatINR(invoice.sgst_amount)}
                </td>
              </tr>
              {hasIgst && (
                <tr>
                  <td
                    className="py-1.5 px-3 text-center font-semibold text-white border"
                    style={{ backgroundColor: SLATE, borderColor: BORDER }}
                  >
                    IGST
                  </td>
                  <td
                    className="py-1.5 px-3 text-right border whitespace-nowrap"
                    style={{ borderColor: BORDER }}
                  >
                    ₹{formatINR(invoice.igst_amount)}
                  </td>
                </tr>
              )}
              {hasRoundOff && (
                <tr>
                  <td
                    className="py-1.5 px-3 text-center font-semibold text-white border"
                    style={{ backgroundColor: SLATE, borderColor: BORDER }}
                  >
                    {isMr ? "पूर्णांक" : "Round Off"}
                  </td>
                  <td
                    className="py-1.5 px-3 text-right border whitespace-nowrap"
                    style={{ borderColor: BORDER }}
                  >
                    ₹{formatINR(invoice.round_off_amount)}
                  </td>
                </tr>
              )}
              <tr>
                <td
                  className="py-2 px-3 text-center font-bold text-white border tracking-wide"
                  style={{ backgroundColor: SLATE_DARK, borderColor: SLATE_DARK }}
                >
                  {isMr ? "एकूण" : "TOTAL"}
                </td>
                <td
                  className="py-2 px-3 text-right font-bold text-sm border whitespace-nowrap"
                  style={{ borderColor: BORDER, color: SLATE_DARK }}
                >
                  ₹{formatINR(invoice.grand_total)}
                </td>
              </tr>
              {invoice.invoice_type === "TAX_INVOICE" &&
                invoice.items.length > 0 &&
                invoice.items.every((it) => it.is_tax_inclusive !== false) && (
                  <tr>
                    <td colSpan={2} className="pt-1 text-right text-[10px] text-[#64748B]">
                      {isMr ? "* सर्व किमती GST सह आहेत" : "* Prices are inclusive of GST"}
                    </td>
                  </tr>
                )}
            </tbody>
          </table>
        </section>

        {/* Terms & Authorized Signatory */}
        {(cfg.show_terms_and_conditions && (invoice.terms_and_conditions || cfg.terms_and_conditions)) ||
        cfg.show_authorized_signature ? (
          <section className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 pt-3">
            <div className="max-w-sm text-[11px] text-[#64748B]">
              {cfg.show_terms_and_conditions &&
                (invoice.terms_and_conditions || cfg.terms_and_conditions) && (
                  <p>
                    <span className="font-semibold text-[#262E38]">
                      {isMr ? "अटी व शर्ती: " : "Terms: "}
                    </span>
                    {invoice.terms_and_conditions || cfg.terms_and_conditions}
                  </p>
                )}
            </div>
            {cfg.show_authorized_signature && (
              <div className="text-right space-y-1 shrink-0">
                <p className="text-[11px] font-semibold text-[#475569]">
                  {isMr ? `${cfg.business_name_en} करिता` : `For ${cfg.business_name_en}`}
                </p>
                {cfg.signature_image_url ? (
                  <img
                    src={cfg.signature_image_url}
                    alt="Authorized Signature"
                    className="h-11 w-auto object-contain ml-auto"
                  />
                ) : (
                  <div className="h-9" />
                )}
                <p
                  className="text-[11px] font-semibold border-t pt-1 inline-block px-3"
                  style={{ borderColor: BORDER, color: SLATE }}
                >
                  {cfg.authorized_signatory_label}
                </p>
              </div>
            )}
          </section>
        ) : null}
      </div>

      {/* Footer Contact Strip + Bottom-Left Arcs */}
      <footer className="relative z-10 mt-6 pt-4 pb-6 px-7 sm:px-11 flex justify-end">
        <div className="w-full sm:w-3/5 grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-2 text-[11px] text-[#475569] pl-24 sm:pl-16">
          {cfg.mobile && (
            <div className="flex items-center gap-2">
              <span
                className="h-5 w-5 rounded-full flex items-center justify-center text-white shrink-0"
                style={{ backgroundColor: SLATE }}
              >
                <Phone className="h-2.5 w-2.5" />
              </span>
              <span>{cfg.mobile}</span>
            </div>
          )}
          {cfg.email && (
            <div className="flex items-center gap-2">
              <span
                className="h-5 w-5 rounded-full flex items-center justify-center text-white shrink-0"
                style={{ backgroundColor: SLATE }}
              >
                <Mail className="h-2.5 w-2.5" />
              </span>
              <span className="truncate">{cfg.email}</span>
            </div>
          )}
          {cfg.address && (
            <div className="flex items-start gap-2 sm:col-span-2">
              <span
                className="h-5 w-5 rounded-full flex items-center justify-center text-white shrink-0 mt-0.5"
                style={{ backgroundColor: SLATE }}
              >
                <MapPin className="h-2.5 w-2.5" />
              </span>
              <span className="leading-snug">{cfg.address}</span>
            </div>
          )}
        </div>
      </footer>

      {/* Decorative bottom-left layered arcs */}
      <div className="absolute bottom-3 left-0 z-0 leading-none">
        <BottomLeftArc />
      </div>

      {/* Bottom thin gold bar */}
      <div className="h-3 w-full shrink-0" style={{ backgroundColor: GOLD }} />
    </article>
  );
}

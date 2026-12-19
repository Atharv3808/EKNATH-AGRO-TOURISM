export interface HealthCheckResponse {
  status: "healthy" | "degraded";
  service: string;
  timestamp: string;
  timezone: string;
  checks: {
    database: { status: string; detail?: string };
    redis: { status: string; detail?: string };
  };
}

export interface AuthUser {
  id: number;
  email: string;
  username: string;
  first_name: string;
  last_name: string;
  role_code: string | null;
  role_name: string | null;
  has_pin?: boolean;
}

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface Customer {
  id: number;
  name: string;
  mobile: string;
  alternate_mobile?: string;
  email: string;
  address?: string;
  city: string;
  state: string;
  state_code: string;
  gstin?: string;
  customer_type: "INDIVIDUAL" | "BUSINESS";
  is_active?: boolean;
}

export interface Service {
  id: number;
  description?: string;
  gst_summary?: { gst_rate: string; cgst_rate: string; sgst_rate: string; igst_rate: string; sac_code: string; itc_eligible: boolean; requires_supply_confirmation: boolean; taxable_value?: string; cgst_amount?: string; sgst_amount?: string; total_tax?: string; line_total?: string } | null;
  category?: number;
  category_code?: string;
  category_name_mr?: string;
  name: string;
  name_mr?: string;
  code: string;
  icon_key?: string;
  is_addon?: boolean;
  parent_category_codes?: string;
  unit: string;
  base_price: string;
  sac_code?: string;
  default_gst_rate?: string;
  category_name: string;
  is_active: boolean;
}

export interface ResourceAvailabilityItem {
  id: number;
  code: string;
  name: string;
  resource_type: "COTTAGE" | "TENT" | "HALL" | "LAWN" | "OTHER";
  capacity: number;
  base_rate: string;
  occupancy_status: "AVAILABLE" | "OCCUPIED" | "MAINTENANCE";
  service: number | null;
  service_category: number | null;
  is_available: boolean;
  conflict_reason: string;
}

export type BookingStatus =
  | "ENQUIRY"
  | "TENTATIVE"
  | "CONFIRMED"
  | "CHECKED_IN"
  | "CHECKED_OUT"
  | "CANCELLED"
  | "NO_SHOW";

export interface BookingItem {
  id?: number;
  service?: number | null;
  service_name?: string | null;
  service_category?: number | null;
  service_category_name?: string | null;
  resource?: number | null;
  resource_name?: string | null;
  resource_type?: string | null;
  description: string;
  quantity: string;
  unit_price: string;
  line_total?: string;
  discount_amount?: string;
  start_datetime?: string;
  end_datetime?: string;
  notes?: string;
}

export interface LinkedInvoiceSummary {
  id: number;
  invoice_number: string | null;
  draft_reference: string;
  status: "DRAFT" | "ISSUED" | "PARTIALLY_PAID" | "PAID" | "CANCELLED";
  invoice_date: string;
  grand_total: string;
  advance_received: string;
  paid_amount: string;
  balance_due: string;
}

export interface Booking {
  id: number;
  booking_reference: string;
  customer: number;
  customer_name: string;
  customer_mobile: string;
  customer_gstin?: string;
  customer_state_code?: string;
  customer_address?: string;
  booking_kind: "OVERNIGHT" | "DAY_PICNIC" | "EVENT" | "CATERING";
  booking_scope: "INDIVIDUAL" | "GROUP";
  status: BookingStatus;
  booking_date: string;
  start_datetime: string;
  end_datetime: string;
  guest_count: number;
  confirmed_guest_count: number | null;
  special_requirements: string;
  internal_notes: string;
  actual_check_in_at: string | null;
  actual_check_out_at: string | null;
  check_in_notes: string;
  check_out_notes: string;
  cancellation_reason: string;
  estimated_value: string;
  agreed_value: string;
  advance_received: string;
  additional_received: string;
  refunded_amount: string;
  total_collected: string;
  outstanding_amount: string;
  billing_status?: "NOT_BILLED" | "PARTIALLY_BILLED" | "FULLY_BILLED";
  payment_status?: "UNPAID" | "PARTIALLY_PAID" | "PAID" | "REFUNDED";
  billed_amount?: string;
  linked_invoices?: LinkedInvoiceSummary[];
  payments?: {
    id: number;
    payment_reference: string;
    payment_type: string;
    payment_method: string;
    amount: string;
    payment_date: string;
    transaction_id: string;
  }[];
  items: BookingItem[];
}

export interface BookingLedgerEntry {
  id: number;
  entry_type: "ADVANCE" | "PARTIAL_PAYMENT" | "FINAL_PAYMENT" | "REFUND" | "ADJUSTMENT";
  payment_method: "CASH" | "UPI" | "BANK_TRANSFER" | "CARD" | "OTHER";
  amount: string;
  transaction_reference: string;
  entry_date: string;
  notes: string;
  recorded_by_email: string | null;
}

export interface BookingLedgerResponse {
  booking_id: number;
  booking_reference: string;
  status: BookingStatus;
  estimated_value: string;
  agreed_value: string;
  advance_received: string;
  additional_received: string;
  refunded_amount: string;
  total_collected: string;
  outstanding_amount: string;
  entries: BookingLedgerEntry[];
}

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";

let refreshPromise: Promise<string | null> | null = null;

export function clearAuthStorage() {
  localStorage.removeItem("access_token");
  localStorage.removeItem("refresh_token");
  localStorage.removeItem("auth_user");
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event("auth:expired"));
  }
}

async function tryRefreshAccessToken(): Promise<string | null> {
  if (refreshPromise) return refreshPromise;
  const refresh = localStorage.getItem("refresh_token");
  if (!refresh) {
    clearAuthStorage();
    return null;
  }

  refreshPromise = (async () => {
    try {
      const res = await fetch(`${API_BASE_URL}/auth/refresh/`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ refresh }),
      });
      if (!res.ok) {
        clearAuthStorage();
        return null;
      }
      const data = await res.json();
      if (data?.access) {
        localStorage.setItem("access_token", data.access);
        if (data?.refresh) localStorage.setItem("refresh_token", data.refresh);
        return data.access as string;
      }
      clearAuthStorage();
      return null;
    } catch {
      return null;
    } finally {
      refreshPromise = null;
    }
  })();

  return refreshPromise;
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const doRequest = (token: string | null) => {
    const headers: Record<string, string> = {
      Accept: "application/json",
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...((options.headers as Record<string, string>) || {}),
    };
    return fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers,
    });
  };

  const isLogin = path.startsWith("/auth/login");
  let response = await doRequest(isLogin ? null : localStorage.getItem("access_token"));

  if (
    response.status === 401 &&
    !path.startsWith("/auth/login") &&
    !path.startsWith("/auth/refresh")
  ) {
    const newToken = await tryRefreshAccessToken();
    if (newToken) {
      response = await doRequest(newToken);
    }
  }

  if (response.status === 204 || response.status === 205) {
    return undefined as T;
  }

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    if (response.status === 401 && !path.startsWith("/auth/login")) {
      clearAuthStorage();
    }
    const message =
      data?.detail ||
      (typeof data === "object" ? JSON.stringify(data) : `HTTP ${response.status}`);
    throw new Error(message);
  }
  return data as T;
}

export async function downloadAuthenticatedFile(
  path: string,
  fallbackFilename: string
): Promise<void> {
  const doFetch = (token: string | null) =>
    fetch(`${API_BASE_URL}${path}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });

  let response = await doFetch(localStorage.getItem("access_token"));
  if (response.status === 401) {
    const newToken = await tryRefreshAccessToken();
    if (newToken) {
      response = await doFetch(newToken);
    }
  }

  if (!response.ok) {
    const errData = await response.json().catch(() => ({}));
    throw new Error(errData?.detail || `Download failed (HTTP ${response.status})`);
  }

  const blob = await response.blob();
  const disposition = response.headers.get("Content-Disposition") || "";
  const match = disposition.match(/filename="?([^";]+)"?/i);
  const filename = match?.[1] || fallbackFilename;

  const blobUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = blobUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
}

export async function fetchHealthStatus(): Promise<HealthCheckResponse> {
  const response = await fetch(`${API_BASE_URL}/health/`, {
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    throw new Error(`Health check failed with HTTP ${response.status}`);
  }
  return response.json();
}

export interface InvoiceItem {
  id?: number;
  service?: number | null;
  description: string;
  sac_code: string;
  quantity: string;
  unit_price: string;
  discount_amount: string;
  is_tax_inclusive?: boolean;
  tax_adjustment_for?: number | null;
  tax_adjustment_base?: string;
  taxable_value?: string;
  gst_rate: string;
  cgst_amount?: string;
  sgst_amount?: string;
  igst_amount?: string;
  line_total?: string;
  itc_eligible?: boolean;
}

export interface Invoice {
  id: number;
  invoice_number: string | null;
  draft_reference: string;
  invoice_type: "TAX_INVOICE" | "CREDIT_NOTE" | "DEBIT_NOTE";
  customer: number;
  customer_name: string;
  customer_mobile: string;
  customer_gstin: string;
  parent_invoice?: number | null;
  gst_adjustment_available?: boolean;
  gst_adjustment_notes?: { id: number; invoice_number: string; grand_total: string }[];
  customer_address?: string;
  payment_mode_summary?: string;
  terms_and_conditions?: string;
  template_config?: InvoiceTemplateConfig;
  booking: number | null;
  booking_reference: string | null;
  status: "DRAFT" | "ISSUED" | "PARTIALLY_PAID" | "PAID" | "CANCELLED";
  invoice_date: string;
  place_of_supply_state: string;
  place_of_supply_state_code: string;
  supply_type: "INTRA_STATE" | "INTER_STATE";
  subtotal_amount: string;
  discount_amount: string;
  taxable_amount: string;
  cgst_amount: string;
  sgst_amount: string;
  igst_amount: string;
  round_off_amount: string;
  grand_total: string;
  amount_in_words: string;
  amount_in_words_mr?: string;
  whatsapp_share_url?: string;
  rate_wise_breakdown?: {
    gst_rate: string;
    taxable_value: string;
    cgst_amount: string;
    sgst_amount: string;
    igst_amount: string;
    total_tax: string;
    line_total: string;
  }[];
  advance_received: string;
  paid_amount: string;
  balance_due: string;
  items: InvoiceItem[];
}

export interface PaymentRecord {
  id: number;
  payment_reference: string;
  customer: number;
  customer_name: string;
  payment_type: "ADVANCE" | "PARTIAL" | "FINAL" | "REFUND";
  payment_method: "CASH" | "UPI" | "BANK_TRANSFER" | "CARD" | "OTHER";
  amount: string;
  transaction_id: string;
  payment_date: string;
  notes: string;
}

export interface ExpenseRecord {
  id: number;
  expense_reference: string;
  expense_date: string;
  category: string;
  vendor: number | null;
  vendor_name: string | null;
  description: string;
  amount: string;
  gst_amount: string;
  total_amount: string;
  is_itc_eligible: boolean;
  payment_method: string;
}

export interface VendorRecord {
  id: number;
  name: string;
  contact_person: string;
  mobile: string;
  email: string;
  gstin: string;
  category: string;
  is_active: boolean;
}

export interface DashboardSummary {
  range: { start_date: string; end_date: string };
  kpis: {
    today_revenue: string;
    today_collections: string;
    total_invoices: number;
    pending_customer_payments: string;
    total_advance_received: string;
    period_invoiced_revenue: string;
    period_expenses: string;
    estimated_operating_surplus: string;
    total_bookings: number;
    upcoming_bookings: number;
    bookings_awaiting_billing?: number;
    paid_invoices?: number;
    pending_invoices?: number;
  };
  today_summary?: {
    date: string;
    invoices_count: number;
    invoiced_total: string;
    cash_collected: string;
    upi_bank_collected: string;
    expenses_total: string;
    estimated_profit: string;
  };
  charts: {
    revenue_trend: { date: string; revenue: string }[];
    expense_breakdown: { category: string; total: string }[];
    payment_methods: { method: string; total: string }[];
    booking_stats: { status: string; count: number }[];
  };
  recent_invoices: {
    id: number;
    invoice_number: string;
    customer_name: string;
    grand_total: string;
    status: string;
    invoice_date: string;
  }[];
  recent_payments: {
    id: number;
    payment_reference: string;
    customer_name: string;
    amount: string;
    payment_method: string;
    payment_date: string;
  }[];
}

export interface ServiceCategoryGSTSummary {
  sac_code: string;
  gst_rate: string;
  cgst_rate: string;
  sgst_rate: string;
  igst_rate: string;
  itc_eligible: boolean;
  itc_warning_message: string;
}

export interface ServiceCategoryImageRecord {
  id: number;
  category: number | null;
  category_name: string | null;
  image_url: string | null;
  source_filename: string;
  detected_subject: string;
  alt_text: string;
  is_primary: boolean;
  sort_order: number;
  created_at: string;
}

export interface ServiceCategoryRecord {
  id: number;
  name: string;
  name_mr?: string;
  code: string;
  description: string;
  image: string | null;
  image_url: string | null;
  image_alt_text: string;
  starting_price: string | null;
  sort_order: number;
  is_active: boolean;
  gst_summary: ServiceCategoryGSTSummary | null;
  gallery_images?: ServiceCategoryImageRecord[];
}

export interface InvoiceTemplateConfig {
  id?: number;
  logo_url: string | null;
  signature_image_url: string | null;
  business_name_mr: string;
  business_name_en: string;
  legal_entity_name: string;
  gstin: string;
  pan_number: string;
  address: string;
  mobile: string;
  email: string;
  bank_name: string;
  bank_account_name: string;
  bank_account_number: string;
  bank_ifsc: string;
  footer_text: string;
  authorized_signatory_label: string;
  terms_and_conditions: string;
  header_layout: "classic_split" | "centered" | "left_logo";
  logo_size: "sm" | "md" | "lg";
  logo_alignment: "left" | "center" | "right";
  business_name_alignment: "left" | "center" | "right";
  invoice_title: string;
  primary_color: string;
  table_header_style: "solid" | "tinted";
  font_size: "sm" | "md" | "lg";
  page_margin: "compact" | "normal" | "relaxed";
  border_style: "subtle" | "classic";
  signature_position: "right" | "left";
  show_logo: boolean;
  show_marathi_name: boolean;
  show_customer_gstin: boolean;
  show_customer_address: boolean;
  show_bank_details: boolean;
  show_payment_details: boolean;
  show_payment_summary: boolean;
  show_amount_in_words: boolean;
  show_authorized_signature: boolean;
  show_terms_and_conditions: boolean;
  show_sac_code: boolean;
  use_bilingual_table_headers: boolean;
}

async function uploadAuthenticatedForm<T>(path: string, form: FormData): Promise<T> {
  const doUpload = (token: string | null) =>
    fetch(`${API_BASE_URL}${path}`, {
      method: "POST",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: form,
    });

  let response = await doUpload(localStorage.getItem("access_token"));
  if (response.status === 401) {
    const newToken = await tryRefreshAccessToken();
    if (newToken) {
      response = await doUpload(newToken);
    }
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    if (response.status === 401) clearAuthStorage();
    throw new Error(data?.detail || JSON.stringify(data) || `HTTP ${response.status}`);
  }
  return data as T;
}

export async function uploadTemplateAsset(
  assetType: "logo" | "signature_image",
  file: File
): Promise<InvoiceTemplateConfig> {
  const form = new FormData();
  form.append("asset_type", assetType);
  form.append("file", file);
  return uploadAuthenticatedForm<InvoiceTemplateConfig>("/invoice-template/asset/", form);
}

export async function uploadGalleryImage(
  file: File,
  categoryId: number | null,
  altText: string,
  isPrimary: boolean
): Promise<ServiceCategoryImageRecord> {
  const form = new FormData();
  form.append("image", file);
  if (categoryId) form.append("category", String(categoryId));
  if (altText) form.append("image_alt_text", altText);
  form.append("is_primary", String(isPrimary));
  return uploadAuthenticatedForm<ServiceCategoryImageRecord>("/service-category-images/", form);
}

export async function uploadCategoryImage(
  categoryId: number,
  file: File,
  altText?: string
): Promise<ServiceCategoryRecord> {
  const form = new FormData();
  form.append("image", file);
  if (altText) form.append("image_alt_text", altText);
  return uploadAuthenticatedForm<ServiceCategoryRecord>(
    `/service-categories/${categoryId}/image/`,
    form
  );
}

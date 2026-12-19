import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { DashboardPage } from "./DashboardPage";

describe("DashboardPage GST display", () => {
  it("renders GST Collected using cgst_total, sgst_total, igst_total / total_gst from backend", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/dashboard/summary/")) {
          return new Response(
            JSON.stringify({
              range: { start_date: "2026-12-01", end_date: "2026-12-19" },
              kpis: {
                today_revenue: "5250.00",
                today_collections: "5250.00",
                total_invoices: 1,
                pending_customer_payments: "0.00",
                total_advance_received: "0.00",
                period_invoiced_revenue: "5250.00",
                period_expenses: "0.00",
                estimated_operating_surplus: "5000.00",
                total_bookings: 1,
                upcoming_bookings: 0,
                bookings_awaiting_billing: 0,
                paid_invoices: 1,
                pending_invoices: 0,
              },
              charts: {
                revenue_trend: [],
                expense_breakdown: [],
                payment_methods: [],
                booking_stats: [],
              },
              recent_invoices: [],
              recent_payments: [],
            }),
            { status: 200, headers: { "Content-Type": "application/json" } }
          );
        }
        if (url.includes("/reports/gst/")) {
          return new Response(
            JSON.stringify({
              summary: {
                taxable_sales: "5000.00",
                cgst_total: "125.00",
                sgst_total: "125.00",
                igst_total: "0.00",
              },
            }),
            { status: 200, headers: { "Content-Type": "application/json" } }
          );
        }
        return new Response(JSON.stringify({ count: 0, next: null, previous: null, results: [] }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      })
    );

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <DashboardPage />
        </MemoryRouter>
      </QueryClientProvider>
    );

    expect(await screen.findByText("₹250.00")).toBeInTheDocument();
  });
});

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import * as api from "./lib/api";

const testUser = { id: 1, email: "staff@example.test", username: "staff", first_name: "Staff", last_name: "", role_code: "STAFF", role_name: "Staff" };

describe("App Navigation & Core Screens", () => {
  beforeEach(() => {
    localStorage.setItem("access_token", "test-access");
    localStorage.setItem("refresh_token", "test-refresh");
  });
  afterEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
  });
  it("renders system health on /settings", async () => {
    vi.spyOn(api, "apiFetch").mockImplementation(async (path: string) => path === "/auth/me/" ? testUser : {});
    vi.spyOn(api, "fetchHealthStatus").mockResolvedValueOnce({
      status: "healthy",
      service: "eknath-agro-tourism-api",
      timestamp: "2026-12-17T14:05:00+05:30",
      timezone: "Asia/Kolkata",
      checks: {
        database: { status: "ok" },
        redis: { status: "ok" },
      },
    });

    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={["/settings"]}>
          <App />
        </MemoryRouter>
      </QueryClientProvider>
    );

    expect((await screen.findAllByText("Eknath Agro Tourism")).length).toBeGreaterThan(0);
    fireEvent.click(screen.getByRole("button", { name: "System Health" }));
    await waitFor(() => {
      expect(screen.getByText("healthy")).toBeInTheDocument();
    });
    expect(screen.getByText("PostgreSQL")).toBeInTheDocument();
    expect(screen.getByText("Billing & Invoices")).toBeInTheDocument();
  });

  it("renders booking dashboard route", async () => {
    vi.spyOn(api, "apiFetch").mockImplementation(async (path: string) => path === "/auth/me/" ? testUser : ({
      date: "2026-12-17",
      counts: {
        daily_arrivals: 2,
        daily_departures: 1,
        current_checked_in: 3,
        upcoming_confirmed: 5,
        cancelled: 0,
        resources_total: 10,
        resources_occupied: 3,
        resources_maintenance: 0,
      },
      results: [],
      count: 0,
      next: null,
      previous: null,
    }));

    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={["/bookings"]}>
          <App />
        </MemoryRouter>
      </QueryClientProvider>
    );

    expect(await screen.findByText("Booking & Operations")).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText("Today's Arrivals")).toBeInTheDocument();
    });
  });

  it("renders reception billing workspace with visual category cards", async () => {
    vi.spyOn(api, "apiFetch").mockImplementation(async (path: string) => {
      if (path === "/auth/me/") return testUser;
      if (path.startsWith("/gst/categories/")) {
        return {
          results: [
            {
              id: 1,
              name: "Cottage Accommodation",
              code: "COTTAGE_UPTO_7500",
              description: "Luxury agro cottages",
              image: null,
              image_url: null,
              image_alt_text: "",
              starting_price: "4500.00",
              sort_order: 1,
              is_active: true,
              gst_summary: {
                sac_code: "996311",
                gst_rate: "5.00",
                cgst_rate: "2.50",
                sgst_rate: "2.50",
                igst_rate: "5.00",
                itc_eligible: false,
                itc_warning_message: "ITC not available",
              },
            },
          ],
          count: 1,
          next: null,
          previous: null,
        };
      }
      return { results: [], count: 0, next: null, previous: null };
    });

    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={["/invoices/new"]}>
          <App />
        </MemoryRouter>
      </QueryClientProvider>
    );

    expect(await screen.findByText("Reception Billing Workspace")).toBeInTheDocument();
    expect(screen.getByText("Finalize & Issue Invoice")).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getAllByText("Cottage Accommodation").length).toBeGreaterThanOrEqual(1);
    });
    expect(screen.getByText("From ₹4500.00")).toBeInTheDocument();
  });
});

describe("Protected routes", () => {
  afterEach(() => { localStorage.clear(); vi.restoreAllMocks(); });
  it.each(["/", "/invoices/new", "/reports", "/bookings/123"])("redirects signed-out visitors from %s", async (path) => {
    localStorage.clear();
    const fetch = vi.spyOn(api, "apiFetch");
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(<QueryClientProvider client={client}><MemoryRouter initialEntries={[path]}><App /></MemoryRouter></QueryClientProvider>);
    expect(await screen.findByText("Staff sign in")).toBeInTheDocument();
    expect(screen.queryByText("Guest Session")).not.toBeInTheDocument();
    expect(fetch).not.toHaveBeenCalled();
  });
  it("rejects an unverified stored session", async () => {
    localStorage.setItem("access_token", "expired");
    vi.spyOn(api, "apiFetch").mockRejectedValue(new Error("Invalid session"));
    const client = new QueryClient();
    render(<QueryClientProvider client={client}><MemoryRouter><App /></MemoryRouter></QueryClientProvider>);
    expect(await screen.findByText("Staff sign in")).toBeInTheDocument();
    expect(localStorage.getItem("access_token")).toBeNull();
  });
});

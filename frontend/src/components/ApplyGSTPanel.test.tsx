import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import * as api from "../lib/api";
import { ApplyGSTPanel } from "./ApplyGSTPanel";

describe("Apply GST from report", () => {
  afterEach(() => vi.restoreAllMocks());
  it("previews a matched rule and issues a linked note only on click", async () => {
    const request = vi.spyOn(api, "apiFetch").mockImplementation(async (_path, options) => {
      if (options?.method === "POST") return { id: 42 };
      return { place_of_supply_state_code: "27", lines: [{
        item_id: 7, description: "Cottage", taxable_value: "4000.00", suggested_rule_id: 3,
        options: [{ rule_id: 3, name: "Cottage", sac_code: "996311", gst_rate: "5",
          total_tax: "200.00", cgst_amount: "100.00", sgst_amount: "100.00", igst_amount: "0.00" }],
      }] };
    });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(<QueryClientProvider client={client}><MemoryRouter initialEntries={["/reports"]}>
      <Routes>
        <Route path="/reports" element={<ApplyGSTPanel invoiceId={1} initialState="27" embedded />} />
        <Route path="/invoices/:id" element={<p>Note opened</p>} />
      </Routes>
    </MemoryRouter></QueryClientProvider>);
    expect(await screen.findByText("GST to issue ₹200.00")).toBeInTheDocument();
    expect(request.mock.calls.some(([, options]) => options?.method === "POST")).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: "Apply GST & issue debit note" }));
    expect(await screen.findByText("Note opened")).toBeInTheDocument();
    await waitFor(() => expect(request).toHaveBeenCalledWith("/invoices/1/apply-gst/", {
      method: "POST", body: JSON.stringify({ place_of_supply_state_code: "27", lines: { "7": 3 } }),
    }));
  });
});

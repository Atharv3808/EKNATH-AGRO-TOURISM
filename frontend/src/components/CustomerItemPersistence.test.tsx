import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SearchableSelect } from "./SearchableSelect";
import { QuickAddCustomerModal } from "./QuickAddCustomerModal";
import { ToastProvider } from "./ui";
import * as api from "../lib/api";

describe("Reusable customer & item search components", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("filters SearchableSelect options by name, sublabel, or keywords", () => {
    const onChange = vi.fn();
    render(
      <SearchableSelect
        ariaLabel="Select Customer"
        value=""
        onChange={onChange}
        options={[
          { value: "1", label: "Rajesh Patil", sublabel: "9876543210", keywords: "patil pune" },
          { value: "2", label: "Sneha Deshmukh", sublabel: "9111122222", keywords: "satara" },
        ]}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: "Select Customer" }));
    fireEvent.change(screen.getByPlaceholderText("Type to search..."), {
      target: { value: "91111" },
    });
    expect(screen.queryByText("Rajesh Patil")).not.toBeInTheDocument();
    fireEvent.click(screen.getByText("Sneha Deshmukh"));
    expect(onChange).toHaveBeenCalledWith("2");
  });

  it("warns on duplicate mobile in QuickAddCustomerModal and lets operator reuse existing", async () => {
    vi.spyOn(api, "apiFetch").mockImplementation(async (path: string) => {
      if (path.startsWith("/customers/check-duplicate/")) {
        return {
          duplicates: [
            {
              id: 42,
              name: "Existing Guest",
              mobile: "9876543210",
              customer_type: "INDIVIDUAL",
              state: "Maharashtra",
              state_code: "27",
            },
          ],
        };
      }
      return {};
    });

    const onCreated = vi.fn();
    const onClose = vi.fn();
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });

    render(
      <QueryClientProvider client={qc}>
        <ToastProvider>
          <QuickAddCustomerModal open onClose={onClose} onCreated={onCreated} />
        </ToastProvider>
      </QueryClientProvider>
    );

    fireEvent.change(screen.getByPlaceholderText("10-digit mobile number"), {
      target: { value: "9876543210" },
    });

    await waitFor(() => {
      expect(screen.getByText("Use Existing Customer")).toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: "Save & Select Customer" })).toBeDisabled();

    fireEvent.click(screen.getByText("Use Existing Customer"));
    expect(onCreated).toHaveBeenCalledWith(expect.objectContaining({ id: 42, name: "Existing Guest" }));
    expect(onClose).toHaveBeenCalled();
  });
});

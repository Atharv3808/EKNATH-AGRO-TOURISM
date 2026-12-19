import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { InvoiceSummary } from "./InvoiceSummary";

describe("InvoiceSummary", () => {
  it("shows the backend round-off and GST status", () => {
    render(<InvoiceSummary taxableAmount="3999.50" cgstAmount="100.00" sgstAmount="100.00"
      igstAmount="0.00" grandTotal="4200.00" roundOff="0.50" gstReady={false}
      advanceReceived="0" onAdvanceChange={() => {}} balanceDue={4200}
      saving={false} onIssue={() => {}} onSaveDraft={() => {}} />);
    expect(screen.getByText("Round off")).toBeInTheDocument();
    expect(screen.getByText("₹0.50")).toBeInTheDocument();
    expect(screen.getByText("GST pending")).toBeInTheDocument();
  });
});

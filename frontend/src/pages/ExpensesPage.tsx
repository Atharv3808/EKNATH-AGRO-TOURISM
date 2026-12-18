import { useState, type FormEvent } from "react";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { apiFetch, type ExpenseRecord, type PaginatedResponse } from "../lib/api";
import {
  DataTable, ListSearch, ListPagination,
  EmptyState,
  LoadingSkeleton,
  Modal,
  PageHeader,
  PrimaryButton,
  SecondaryButton,
  type DataTableColumn,
} from "../components/ui";
import { StatusBadge } from "../components/StatusBadge";

export function ExpensesPage() {
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const queryClient = useQueryClient();
  const [showForm, setShowForm] = useState(false);
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState("FOOD_GROCERIES");
  const [amount, setAmount] = useState("");
  const [gstAmount, setGstAmount] = useState("0.00");
  const [itcEligible, setItcEligible] = useState(false);
  const [error, setError] = useState("");

  const { data, isLoading, isError, error: fetchError } = useQuery({
    placeholderData: keepPreviousData,
    queryKey: ["expenses", search, page],
    queryFn: () => apiFetch<PaginatedResponse<ExpenseRecord>>(`/expenses/?search=${encodeURIComponent(search)}&page=${page}`),
  });

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await apiFetch("/expenses/", {
        method: "POST",
        body: JSON.stringify({
          description,
          category,
          amount,
          gst_amount: gstAmount || "0.00",
          is_itc_eligible: itcEligible,
        }),
      });
      setDescription("");
      setAmount("");
      setGstAmount("0.00");
      setItcEligible(false);
      setShowForm(false);
      queryClient.invalidateQueries({ queryKey: ["expenses"] });
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const columns: DataTableColumn<ExpenseRecord>[] = [
    {
      key: "ref",
      header: "Ref",
      render: (ex) => (
        <span className="font-semibold text-[var(--text-primary)]">{ex.expense_reference}</span>
      ),
    },
    {
      key: "date",
      header: "Date",
      render: (ex) => (
        <span className="text-xs text-[var(--text-secondary)]">{ex.expense_date}</span>
      ),
    },
    {
      key: "category",
      header: "Category",
      render: (ex) => (
        <span className="text-xs text-[var(--text-secondary)]">
          {ex.category.replace(/_/g, " ")}
        </span>
      ),
    },
    {
      key: "description",
      header: "Description",
      render: (ex) => <span className="text-[var(--text-primary)]">{ex.description}</span>,
    },
    {
      key: "total",
      header: "Total (₹)",
      align: "right",
      render: (ex) => (
        <span className="font-semibold text-[var(--text-primary)]">₹{ex.total_amount}</span>
      ),
    },
    {
      key: "itc",
      header: "ITC",
      align: "right",
      render: (ex) => (
        <StatusBadge status={ex.is_itc_eligible ? "ACTIVE" : "INACTIVE"} />
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Expenses & ITC Tracking"
        subtitle="Track operating expenses, vendor bills, and eligible ITC separately."
        actions={
          <PrimaryButton onClick={() => setShowForm(true)}>
            <Plus className="h-4 w-4" /> Record Expense
          </PrimaryButton>
        }
      />

      <Modal
        open={showForm}
        onClose={() => setShowForm(false)}
        title="Record Expense"
        subtitle="Log an operational expense with optional GST and ITC eligibility."
        maxWidth="lg"
      >
        <form onSubmit={handleCreate} className="space-y-4">
          {error && (
            <div className="rounded-xl bg-red-50 border border-red-200 p-3 text-xs text-red-700">
              {error}
            </div>
          )}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input
              required
              placeholder="Description"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="ds-input sm:col-span-2"
            />
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="ds-input"
            >
              <option value="FOOD_GROCERIES">Food &amp; Groceries</option>
              <option value="STAFF_SALARY">Staff Salary</option>
              <option value="ELECTRICITY">Electricity</option>
              <option value="MAINTENANCE">Maintenance</option>
              <option value="REPAIRS">Repairs</option>
              <option value="OTHER">Other</option>
            </select>
            <input
              required
              type="number"
              step="0.01"
              placeholder="Base Amount (₹)"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              className="ds-input"
            />
            <input
              type="number"
              step="0.01"
              placeholder="GST Amount (₹)"
              value={gstAmount}
              onChange={(e) => setGstAmount(e.target.value)}
              className="ds-input"
            />
          </div>
          <label className="inline-flex items-center gap-2 text-xs text-[var(--text-primary)] cursor-pointer">
            <input
              type="checkbox"
              checked={itcEligible}
              onChange={(e) => setItcEligible(e.target.checked)}
              className="accent-[var(--accent-primary)]"
            />
            GST is eligible for Input Tax Credit (ITC)
          </label>
          <div className="flex justify-end gap-2.5 pt-2">
            <SecondaryButton onClick={() => setShowForm(false)}>Cancel</SecondaryButton>
            <PrimaryButton type="submit">Save Expense</PrimaryButton>
          </div>
        </form>
      </Modal>

      {isError && (
        <div className="ds-card border-red-200 bg-red-50/70 p-4 text-sm text-red-700">
          {(fetchError as Error).message}
        </div>
      )}

      {isLoading && <LoadingSkeleton rows={5} />}

      {data && (
        <DataTable
          columns={columns}
          data={data.results}
          toolbar={<ListSearch value={search} onChange={v => { setSearch(v); setPage(1); }} placeholder="Search expenses…" />}
          footer={<ListPagination page={page} count={data.count} hasNext={Boolean(data.next)} onPage={setPage} />}
          rowKey={(ex) => ex.id}
          emptyState={
            <EmptyState
              title="No expenses recorded yet"
              description="Record your first operating expense to track ITC and surplus."
            />
          }
        />
      )}
    </div>
  );
}

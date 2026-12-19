import { useState, type FormEvent } from "react";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { apiFetch, type PaginatedResponse, type VendorRecord } from "../lib/api";
import {
  DataTable,
  ListSearch,
  ListPagination,
  EmptyState,
  LoadingSkeleton,
  Modal,
  PageHeader,
  PrimaryButton,
  SecondaryButton,
  useToast,
  type DataTableColumn,
} from "../components/ui";

export function VendorsPage() {
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [showForm, setShowForm] = useState(false);
  const [name, setName] = useState("");
  const [contactPerson, setContactPerson] = useState("");
  const [mobile, setMobile] = useState("");
  const [category, setCategory] = useState("");
  const [gstin, setGstin] = useState("");
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);

  const { data, isLoading, isError, error } = useQuery({
    placeholderData: keepPreviousData,
    queryKey: ["vendors", search, page],
    queryFn: () => apiFetch<PaginatedResponse<VendorRecord>>(`/vendors/?search=${encodeURIComponent(search)}&page=${page}`),
  });

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    setFormError("");
    setSaving(true);
    try {
      await apiFetch("/vendors/", {
        method: "POST",
        body: JSON.stringify({
          name,
          contact_person: contactPerson,
          mobile,
          category,
          gstin: gstin.toUpperCase(),
        }),
      });
      toast.success("Vendor added.");
      setName("");
      setContactPerson("");
      setMobile("");
      setCategory("");
      setGstin("");
      setShowForm(false);
      queryClient.invalidateQueries({ queryKey: ["vendors"] });
    } catch (err) {
      setFormError((err as Error).message);
    } finally {
      setSaving(false);
    }
  };

  const columns: DataTableColumn<VendorRecord>[] = [
    {
      key: "name",
      header: "Vendor",
      render: (v) => <span className="font-semibold text-[var(--text-primary)]">{v.name}</span>,
    },
    {
      key: "contact",
      header: "Contact",
      render: (v) => (
        <span className="text-[var(--text-secondary)]">{v.contact_person || "-"}</span>
      ),
    },
    {
      key: "mobile",
      header: "Mobile",
      render: (v) => <span className="text-[var(--text-primary)]">{v.mobile}</span>,
    },
    {
      key: "category",
      header: "Category",
      render: (v) => (
        <span className="text-xs text-[var(--text-secondary)]">{v.category || "-"}</span>
      ),
    },
    {
      key: "gstin",
      header: "GSTIN",
      render: (v) => (
        <span className="font-mono text-xs text-[var(--text-secondary)]">{v.gstin || "-"}</span>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Vendors"
        subtitle="Supplier directory, GSTINs, and vendor ledgers."
        actions={
          <PrimaryButton onClick={() => setShowForm(true)}>
            <Plus className="h-4 w-4" /> Add Vendor
          </PrimaryButton>
        }
      />

      <Modal
        open={showForm}
        onClose={() => setShowForm(false)}
        title="Add Vendor"
        subtitle="Register a supplier for expense tracking and ITC verification."
        maxWidth="md"
      >
        <form onSubmit={handleCreate} className="space-y-4">
          {formError && (
            <div role="alert" className="rounded-xl bg-red-50 border border-red-200 p-3 text-xs text-red-700">
              {formError}
            </div>
          )}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input required placeholder="Vendor Name" value={name} onChange={(e) => setName(e.target.value)} className="ds-input sm:col-span-2" />
            <input placeholder="Contact Person" value={contactPerson} onChange={(e) => setContactPerson(e.target.value)} className="ds-input" />
            <input required placeholder="Mobile Number" value={mobile} onChange={(e) => setMobile(e.target.value)} className="ds-input" />
            <input placeholder="Category (e.g. Groceries)" value={category} onChange={(e) => setCategory(e.target.value)} className="ds-input" />
            <input placeholder="GSTIN (Optional)" value={gstin} onChange={(e) => setGstin(e.target.value)} className="ds-input font-mono" />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <SecondaryButton onClick={() => setShowForm(false)}>Cancel</SecondaryButton>
            <PrimaryButton type="submit" disabled={saving}>{saving ? "Saving..." : "Save Vendor"}</PrimaryButton>
          </div>
        </form>
      </Modal>

      {isError && (
        <div className="ds-card border-red-200 bg-red-50/70 p-4 text-sm text-red-700">
          {(error as Error).message}
        </div>
      )}

      {isLoading && <LoadingSkeleton rows={5} />}

      {data && (
        <DataTable
          columns={columns}
          data={data.results}
          toolbar={<ListSearch value={search} onChange={v => { setSearch(v); setPage(1); }} placeholder="Search vendors…" />}
          footer={<ListPagination page={page} count={data.count} hasNext={Boolean(data.next)} onPage={setPage} />}
          rowKey={(v) => v.id}
          emptyState={
            <EmptyState
              title="No vendors found"
              description="Registered suppliers and vendor GSTINs will appear here."
            />
          }
        />
      )}
    </div>
  );
}

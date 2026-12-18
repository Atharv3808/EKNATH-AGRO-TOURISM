import { useMemo, useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { AlertCircle, Calendar, FilePlus2, Home, Plus, Search, Users } from "lucide-react";
import {
  apiFetch,
  type Booking,
  type PaginatedResponse,
  type ServiceCategoryRecord,
} from "../lib/api";
import { StatusBadge } from "../components/StatusBadge";
import {
  DashboardCard,
  DataTable,
  ListPagination,
  EmptyState,
  LoadingSkeleton,
  PageHeader,
  PrimaryButton,
  SecondaryButton,
  type DataTableColumn,
} from "../components/ui";

interface DashboardResponse {
  date: string;
  counts: {
    daily_arrivals: number;
    daily_departures: number;
    current_checked_in: number;
    upcoming_confirmed: number;
    cancelled: number;
    resources_total: number;
    resources_occupied: number;
    resources_maintenance: number;
  };
}

function formatDuration(startIso: string, endIso: string): string {
  const diffMs = Math.max(0, new Date(endIso).getTime() - new Date(startIso).getTime());
  const days = Math.max(1, Math.round(diffMs / 86400000));
  return `${days} ${days === 1 ? "day" : "days"}`;
}

export function BookingsDashboardPage() {
  const navigate = useNavigate();
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");

  const { data: dash, isError: dashError } = useQuery({
    queryKey: ["booking-dashboard"],
    queryFn: () => apiFetch<DashboardResponse>("/bookings/dashboard/"),
  });

  const { data: categoriesData } = useQuery({
    queryKey: ["service-categories-thumbnails"],
    queryFn: () => apiFetch<PaginatedResponse<ServiceCategoryRecord>>("/service-categories/"),
    retry: false,
  });

  const categoryPhotoMap = useMemo(() => {
    const map: Record<number, string> = {};
    categoriesData?.results?.forEach((c) => {
      if (c.image_url) map[c.id] = c.image_url;
    });
    return map;
  }, [categoriesData]);

  const queryParams = new URLSearchParams({ page: String(page) });
  if (search) queryParams.set("search", search);
  if (statusFilter) queryParams.set("status", statusFilter);
  if (dateFrom) queryParams.set("date_from", dateFrom);
  if (dateTo) queryParams.set("date_to", dateTo);

  const {
    data: bookingsData,
    isLoading,
    isError,
    error,
  } = useQuery({
    placeholderData: keepPreviousData,
    queryKey: ["bookings", search, statusFilter, dateFrom, dateTo, page],
    queryFn: () => apiFetch<PaginatedResponse<Booking>>(`/bookings/?${queryParams.toString()}`),
  });

  const columns: DataTableColumn<Booking>[] = [
    {
      key: "ref",
      header: "Reference",
      render: (b) => (
        <Link
          to={`/bookings/${b.id}`}
          className="font-semibold text-[var(--accent-primary)] hover:underline"
        >
          {b.booking_reference}
        </Link>
      ),
    },
    {
      key: "customer",
      header: "Customer",
      render: (b) => (
        <div>
          <div className="font-medium text-[var(--text-primary)]">{b.customer_name}</div>
          <div className="text-xs text-[var(--text-secondary)]">{b.customer_mobile}</div>
        </div>
      ),
    },
    {
      key: "service",
      header: "Service / Kind",
      render: (b) => {
        const firstCatId = b.items?.[0]?.service_category;
        const thumbUrl = firstCatId ? categoryPhotoMap[firstCatId] : undefined;
        return (
          <div className="flex items-center gap-2.5">
            {thumbUrl && (
              <img
                src={thumbUrl}
                alt={b.booking_kind}
                className="h-8 w-10 rounded-lg object-cover border border-[var(--border-subtle)] shrink-0"
              />
            )}
            <div className="min-w-0">
              <div className="text-xs font-medium text-[var(--text-primary)] truncate max-w-[160px]">
                {b.items?.[0]?.description || b.booking_kind.replace(/_/g, " ")}
              </div>
              <div className="text-[11px] text-[var(--text-secondary)]">
                {b.guest_count} guests &bull; {formatDuration(b.start_datetime, b.end_datetime)}
              </div>
            </div>
          </div>
        );
      },
    },
    {
      key: "dates",
      header: "Check-in / Out",
      render: (b) => (
        <div className="text-xs text-[var(--text-secondary)]">
          <div>{new Date(b.start_datetime).toLocaleDateString()}</div>
          <div>to {new Date(b.end_datetime).toLocaleDateString()}</div>
        </div>
      ),
    },
    {
      key: "status",
      header: "Status",
      render: (b) => (
        <div className="flex flex-col gap-1 items-start">
          <StatusBadge status={b.status} />
          {b.billing_status && <StatusBadge status={b.billing_status} />}
        </div>
      ),
    },
    {
      key: "agreed",
      header: "Agreed (₹)",
      align: "right",
      render: (b) => (
        <span className="font-medium text-[var(--text-primary)]">₹{b.agreed_value}</span>
      ),
    },
    {
      key: "balance",
      header: "Balance (₹)",
      align: "right",
      render: (b) => (
        <span
          className={`font-semibold ${
            Number(b.outstanding_amount) > 0
              ? "text-[var(--accent-primary)]"
              : "text-[var(--accent-success)]"
          }`}
        >
          ₹{b.outstanding_amount}
        </span>
      ),
    },
    {
      key: "actions",
      header: "Actions",
      align: "right",
      render: (b) => {
        const activeInv = b.linked_invoices?.find((inv) => inv.status !== "CANCELLED");
        return (
          <div className="inline-flex items-center justify-end gap-2.5">
            {!activeInv && !["CANCELLED", "NO_SHOW"].includes(b.status) ? (
              <button
                type="button"
                onClick={() => navigate(`/invoices/new?booking=${b.id}`)}
                className="inline-flex items-center gap-1 text-xs font-semibold text-[var(--accent-primary)] hover:underline"
              >
                <FilePlus2 className="h-3.5 w-3.5" /> Bill
              </button>
            ) : activeInv ? (
              <Link
                to={`/invoices/${activeInv.id}`}
                className="text-xs font-semibold text-[var(--accent-success)] hover:underline"
              >
                Invoice
              </Link>
            ) : null}
            <Link
              to={`/bookings/${b.id}`}
              className="text-xs font-semibold text-[var(--text-primary)] hover:text-[var(--accent-primary)]"
            >
              Manage
            </Link>
            {!["CANCELLED", "CHECKED_OUT", "NO_SHOW"].includes(b.status) && (
              <Link
                to={`/bookings/${b.id}/edit`}
                className="text-xs font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              >
                Edit
              </Link>
            )}
          </div>
        );
      },
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Booking & Operations"
        subtitle="Manage reservations, arrivals, departures, occupancy, and booking ledgers."
        actions={
          <>
            <Link to="/bookings/availability">
              <SecondaryButton>
                <Home className="h-4 w-4" />
                Availability
              </SecondaryButton>
            </Link>
            <Link to="/bookings/calendar">
              <SecondaryButton>
                <Calendar className="h-4 w-4" />
                Calendar
              </SecondaryButton>
            </Link>
            <Link to="/bookings/new">
              <PrimaryButton>
                <Plus className="h-4 w-4" />
                New Booking
              </PrimaryButton>
            </Link>
          </>
        }
      />

      {!dashError && dash && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <DashboardCard
            label="Today's Arrivals"
            value={dash.counts.daily_arrivals}
            accent="primary"
          />
          <DashboardCard
            label="Today's Departures"
            value={dash.counts.daily_departures}
          />
          <DashboardCard
            label="Checked-In Now"
            value={dash.counts.current_checked_in}
            icon={<Users className="h-4 w-4" />}
            accent="success"
          />
          <DashboardCard
            label="Resources Occupied"
            value={`${dash.counts.resources_occupied} / ${dash.counts.resources_total}`}
            icon={<Home className="h-4 w-4" />}
          />
        </div>
      )}

      {isError && (
        <div className="ds-card border-red-200 bg-red-50/70 p-4 flex items-center gap-2 text-sm text-red-700">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {(error as Error).message}
        </div>
      )}

      {isLoading && <LoadingSkeleton rows={6} />}

      {bookingsData && (
        <DataTable
          columns={columns}
          data={bookingsData.results}
          footer={<ListPagination page={page} count={bookingsData.count} hasNext={Boolean(bookingsData.next)} onPage={setPage} />}
          rowKey={(b) => b.id}
          toolbar={
            <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
              <div className="relative">
                <Search className="h-4 w-4 text-[var(--text-secondary)] absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  value={search}
                  onChange={(e) => { setSearch(e.target.value); setPage(1); }}
                  placeholder="Search ref, customer, mobile..."
                  className="ds-input pl-10"
                />
              </div>
              <select
                value={statusFilter}
                onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}
                className="ds-input"
              >
                <option value="">All Statuses</option>
                <option value="ENQUIRY">Enquiry</option>
                <option value="TENTATIVE">Tentative</option>
                <option value="CONFIRMED">Confirmed</option>
                <option value="CHECKED_IN">Checked In</option>
                <option value="CHECKED_OUT">Checked Out</option>
                <option value="CANCELLED">Cancelled</option>
                <option value="NO_SHOW">No Show</option>
              </select>
              <input
                type="date"
                value={dateFrom}
                onChange={(e) => { setDateFrom(e.target.value); setPage(1); }}
                className="ds-input"
                aria-label="From date"
              />
              <input
                type="date"
                value={dateTo}
                onChange={(e) => { setDateTo(e.target.value); setPage(1); }}
                className="ds-input"
                aria-label="To date"
              />
            </div>
          }
          emptyState={
            <EmptyState
              title="No bookings match your filters"
              description="Try clearing the date or status filters, or create a new booking."
            />
          }
        />
      )}
    </div>
  );
}

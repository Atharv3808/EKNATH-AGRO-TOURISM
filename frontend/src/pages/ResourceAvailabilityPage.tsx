import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, type ResourceAvailabilityItem } from "../lib/api";
import { LoadingSkeleton, PageHeader } from "../components/ui";
import { StatusBadge } from "../components/StatusBadge";

export function ResourceAvailabilityPage() {
  const queryClient = useQueryClient();
  const [startDatetime, setStartDatetime] = useState(() => {
    const d = new Date();
    d.setHours(12, 0, 0, 0);
    return d.toISOString().slice(0, 16);
  });
  const [endDatetime, setEndDatetime] = useState(() => {
    const d = new Date(Date.now() + 86400000);
    d.setHours(10, 0, 0, 0);
    return d.toISOString().slice(0, 16);
  });
  const [resourceType, setResourceType] = useState("");
  const [actionError, setActionError] = useState("");

  const params = new URLSearchParams({
    start_datetime: new Date(startDatetime).toISOString(),
    end_datetime: new Date(endDatetime).toISOString(),
  });
  if (resourceType) params.set("resource_type", resourceType);

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["resource-availability", startDatetime, endDatetime, resourceType],
    queryFn: () =>
      apiFetch<{ resources: ResourceAvailabilityItem[] }>(
        `/resources/availability/?${params.toString()}`
      ),
    enabled: Boolean(startDatetime && endDatetime && endDatetime > startDatetime),
  });

  const toggleMaintenance = async (res: ResourceAvailabilityItem) => {
    setActionError("");
    const nextStatus = res.occupancy_status === "MAINTENANCE" ? "AVAILABLE" : "MAINTENANCE";
    try {
      await apiFetch(`/resources/${res.id}/maintenance/`, {
        method: "POST",
        body: JSON.stringify({ occupancy_status: nextStatus }),
      });
      queryClient.invalidateQueries({ queryKey: ["resource-availability"] });
    } catch (err) {
      setActionError((err as Error).message);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Resource Availability & Inventory"
        subtitle="Real-time availability for cottages, tents, halls, and lawns."
      />

      <div className="ds-card p-5 grid grid-cols-1 md:grid-cols-3 gap-4">
        <div>
          <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
            Check-In
          </label>
          <input
            type="datetime-local"
            value={startDatetime}
            onChange={(e) => setStartDatetime(e.target.value)}
            className="ds-input"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
            Check-Out
          </label>
          <input
            type="datetime-local"
            value={endDatetime}
            onChange={(e) => setEndDatetime(e.target.value)}
            className="ds-input"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
            Resource Type
          </label>
          <select
            value={resourceType}
            onChange={(e) => setResourceType(e.target.value)}
            className="ds-input"
          >
            <option value="">All Types</option>
            <option value="COTTAGE">Cottage</option>
            <option value="TENT">Tent</option>
            <option value="HALL">Hall</option>
            <option value="LAWN">Lawn</option>
          </select>
        </div>
      </div>

      {actionError && (
        <div className="ds-card border-red-200 bg-red-50/70 p-4 text-sm text-red-700">
          {actionError}
        </div>
      )}

      {isLoading && <LoadingSkeleton cards={3} rows={0} />}

      {isError && (
        <div className="ds-card border-red-200 bg-red-50/70 p-4 text-sm text-red-700">
          {(error as Error).message}
        </div>
      )}

      {data && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {data.resources.map((res) => (
            <div
              key={res.id}
              className={`ds-card p-5 flex flex-col justify-between gap-3 ${
                res.is_available
                  ? "border-[var(--accent-success)]/40"
                  : "border-red-200"
              }`}
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] font-semibold uppercase text-[var(--text-secondary)]">
                    {res.resource_type} &bull; {res.code}
                  </span>
                  <StatusBadge status={res.is_available ? "ACTIVE" : "CANCELLED"} />
                </div>
                <h3 className="text-base font-semibold text-[var(--text-primary)] mt-2">
                  {res.name}
                </h3>
                <p className="text-xs text-[var(--text-secondary)] mt-1">
                  Capacity: {res.capacity} &bull; Base Rate: ₹{res.base_rate}
                </p>
                {!res.is_available && (
                  <p className="text-xs text-red-600 mt-2">{res.conflict_reason}</p>
                )}
              </div>

              <div className="pt-3 border-t border-[var(--border-subtle)] flex items-center justify-between text-xs">
                <span className="text-[var(--text-secondary)]">
                  Status: {res.occupancy_status}
                </span>
                {res.occupancy_status !== "OCCUPIED" && (
                  <button
                    type="button"
                    onClick={() => toggleMaintenance(res)}
                    className="font-semibold text-[var(--accent-primary)] hover:underline"
                  >
                    {res.occupancy_status === "MAINTENANCE"
                      ? "Mark Available"
                      : "Set Maintenance"}
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

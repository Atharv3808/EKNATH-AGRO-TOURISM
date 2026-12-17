import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, Cpu, Database, RefreshCw, Server } from "lucide-react";
import { fetchHealthStatus } from "../lib/api";
import { PrimaryButton } from "../components/ui";

export function HealthPage() {
  const { data, isLoading, isError, error, refetch, isFetching } = useQuery({
    queryKey: ["system-health"],
    queryFn: fetchHealthStatus,
    retry: 1,
  });

  return (
    <section className="ds-card p-6 space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-base font-semibold text-[var(--text-primary)]">
            System Health &amp; Connectivity
          </h2>
          <p className="text-xs text-[var(--text-secondary)] mt-0.5">
            Live status of Django API, PostgreSQL database, and Redis broker.
          </p>
        </div>
        <PrimaryButton onClick={() => refetch()} disabled={isFetching} size="sm">
          <RefreshCw className={`h-3.5 w-3.5 ${isFetching ? "animate-spin" : ""}`} />
          Refresh
        </PrimaryButton>
      </div>

      {isLoading && (
        <div className="rounded-2xl bg-[var(--bg-canvas)] border border-[var(--border-subtle)] p-4 text-sm text-[var(--text-secondary)]">
          Checking backend connectivity...
        </div>
      )}

      {isError && (
        <div className="rounded-2xl bg-red-50 border border-red-200 p-4 flex items-start gap-3 text-red-700">
          <AlertTriangle className="h-5 w-5 shrink-0 mt-0.5" />
          <div>
            <p className="font-semibold text-sm">Backend Unreachable</p>
            <p className="text-xs mt-1">{(error as Error).message}</p>
          </div>
        </div>
      )}

      {data && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="rounded-2xl border border-[var(--border-subtle)] p-4 bg-[var(--bg-canvas)]/50">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                API Service
              </span>
              <Server className="h-4 w-4 text-[var(--accent-primary)]" />
            </div>
            <div className="mt-2.5 flex items-center gap-2">
              <CheckCircle2 className="h-5 w-5 text-[var(--accent-success)]" />
              <span className="text-base font-semibold capitalize text-[var(--text-primary)]">
                {data.status}
              </span>
            </div>
            <p className="mt-1 text-xs text-[var(--text-secondary)]">TZ: {data.timezone}</p>
          </div>

          <div className="rounded-2xl border border-[var(--border-subtle)] p-4 bg-[var(--bg-canvas)]/50">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                PostgreSQL
              </span>
              <Database className="h-4 w-4 text-[var(--accent-primary)]" />
            </div>
            <div className="mt-2.5 flex items-center gap-2">
              <CheckCircle2 className="h-5 w-5 text-[var(--accent-success)]" />
              <span className="text-base font-semibold uppercase text-[var(--text-primary)]">
                {data.checks.database.status}
              </span>
            </div>
            <p className="mt-1 text-xs text-[var(--text-secondary)]">Primary relational store</p>
          </div>

          <div className="rounded-2xl border border-[var(--border-subtle)] p-4 bg-[var(--bg-canvas)]/50">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                Redis Cache &amp; Broker
              </span>
              <Cpu className="h-4 w-4 text-[var(--accent-primary)]" />
            </div>
            <div className="mt-2.5 flex items-center gap-2">
              <CheckCircle2 className="h-5 w-5 text-[var(--accent-success)]" />
              <span className="text-base font-semibold uppercase text-[var(--text-primary)]">
                {data.checks.redis.status}
              </span>
            </div>
            <p className="mt-1 text-xs text-[var(--text-secondary)]">Celery &amp; cache ready</p>
          </div>
        </div>
      )}
    </section>
  );
}

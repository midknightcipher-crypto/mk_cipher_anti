"use client";

import { useCallback, useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { fetchBackendHealth } from "@/lib/api-client";
import type { HealthResponse } from "@/types/api";

interface HealthState {
  loading: boolean;
  ok: boolean;
  data: HealthResponse | null;
  error: string | null;
  checkedAt: string | null;
}

export function HealthStatusCard() {
  const [state, setState] = useState<HealthState>({
    loading: true,
    ok: false,
    data: null,
    error: null,
    checkedAt: null,
  });

  const runCheck = useCallback(async () => {
    setState((prev) => ({ ...prev, loading: true, error: null }));
    const result = await fetchBackendHealth();
    setState({
      loading: false,
      ok: result.ok,
      data: result.data,
      error: result.error,
      checkedAt: new Date().toLocaleTimeString(),
    });
  }, []);

  useEffect(() => {
    void runCheck();
  }, [runCheck]);

  return (
    <section
      className="border border-hairline bg-white p-6 md:p-8"
      aria-live="polite"
      aria-label="Live backend health status"
    >
      <div className="flex flex-col gap-4 border-b border-hairline pb-6 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1.5">
          <p className="text-[11px] font-medium uppercase tracking-nav text-stone">
            Live API Diagnostics
          </p>
          <h2 className="font-display text-2xl font-normal tracking-wide text-obsidian">
            Backend &amp; Database Connectivity
          </h2>
        </div>

        <div className="flex items-center gap-3">
          {state.loading ? (
            <Badge variant="muted">Checking</Badge>
          ) : state.ok ? (
            <Badge variant="default">Operational</Badge>
          ) : (
            <Badge variant="outline">Attention Required</Badge>
          )}
          <Button
            variant="outline"
            size="sm"
            onClick={() => void runCheck()}
            disabled={state.loading}
          >
            <RefreshCw className={`mr-2 h-3.5 w-3.5 ${state.loading ? "animate-spin" : ""}`} />
            {state.loading ? "Checking" : "Refresh"}
          </Button>
        </div>
      </div>

      {state.loading && !state.data && !state.error ? (
        <div className="grid gap-6 pt-6 sm:grid-cols-3">
          {[1, 2, 3].map((slot) => (
            <div key={slot} className="space-y-2">
              <div className="h-3 w-20 animate-pulse bg-secondary" />
              <div className="h-6 w-32 animate-pulse bg-secondary" />
            </div>
          ))}
        </div>
      ) : null}

      {!state.loading && state.error ? (
        <div className="mt-6 border border-hairline bg-alabaster p-4 text-sm text-charcoal">
          <p className="font-medium text-obsidian">Connectivity Notice</p>
          <p className="mt-1 text-stone">{state.error}</p>
        </div>
      ) : null}

      {state.data ? (
        <dl className="grid gap-6 pt-6 sm:grid-cols-2 lg:grid-cols-4">
          <div className="space-y-1">
            <dt className="text-[11px] uppercase tracking-nav text-stone">Service</dt>
            <dd className="text-sm font-medium text-obsidian">
              {state.data.service} <span className="text-stone">v{state.data.version}</span>
            </dd>
          </div>
          <div className="space-y-1">
            <dt className="text-[11px] uppercase tracking-nav text-stone">Environment</dt>
            <dd className="text-sm font-medium uppercase text-obsidian">{state.data.environment}</dd>
          </div>
          <div className="space-y-1">
            <dt className="text-[11px] uppercase tracking-nav text-stone">PostgreSQL</dt>
            <dd className="text-sm font-medium uppercase text-obsidian">
              {state.data.database.status}
              {state.data.database.latency_ms !== null
                ? ` (${state.data.database.latency_ms} ms)`
                : ""}
            </dd>
          </div>
          <div className="space-y-1">
            <dt className="text-[11px] uppercase tracking-nav text-stone">Schema Status</dt>
            <dd className="text-sm font-medium text-obsidian">
              {state.data.database.table_count !== null && state.data.database.table_count !== undefined
                ? `${state.data.database.table_count} tables`
                : "Not migrated"}
              {state.data.database.alembic_revision
                ? ` (${state.data.database.alembic_revision})`
                : ""}
            </dd>
          </div>
        </dl>
      ) : null}

      {state.checkedAt ? (
        <p className="mt-6 border-t border-hairline pt-4 text-xs text-stone">
          Last checked at {state.checkedAt}
        </p>
      ) : null}
    </section>
  );
}

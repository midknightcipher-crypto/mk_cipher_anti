"use client";

import { useCallback, useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { ApiClientError, apiFetch } from "@/lib/api-client";

interface LogRow {
  id: string;
  actor_email: string | null;
  action: string;
  entity_type: string;
  changes_json: Record<string, unknown>;
  created_at: string;
}

export default function AdminActivityLogsPage() {
  const [items, setItems] = useState<LogRow[]>([]);
  const [actionFilter, setActionFilter] = useState("");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    const qs = actionFilter.trim() ? `?action=${encodeURIComponent(actionFilter.trim())}` : "";
    try {
      const res = await apiFetch<{ items: LogRow[] }>(`/admin/activity-logs${qs}`);
      setItems(res.items);
    } catch (e) {
      setError(e instanceof ApiClientError ? e.message : "Failed to load logs.");
    }
  }, [actionFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="space-y-6">
      <h2 className="font-display text-3xl text-obsidian">Admin Activity Logs</h2>
      {error ? <p className="border border-destructive/40 bg-white p-3 text-xs text-destructive">{error}</p> : null}
      <Input placeholder="Filter by action (e.g. product, order, coupon)..." value={actionFilter} onChange={(e) => setActionFilter(e.target.value)} className="max-w-sm" />

      <div className="overflow-x-auto border border-hairline bg-white">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-hairline bg-alabaster text-[10px] uppercase tracking-nav text-stone">
            <tr>
              <th className="px-4 py-3">Timestamp</th>
              <th className="px-4 py-3">Actor</th>
              <th className="px-4 py-3">Action</th>
              <th className="px-4 py-3">Entity</th>
              <th className="px-4 py-3">Changes</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-hairline">
            {items.map((l) => (
              <tr key={l.id}>
                <td className="px-4 py-3 text-[10px] text-stone">{new Date(l.created_at).toLocaleString("en-IN")}</td>
                <td className="px-4 py-3">{l.actor_email ?? "system"}</td>
                <td className="px-4 py-3 font-mono font-medium">{l.action}</td>
                <td className="px-4 py-3"><Badge variant="outline">{l.entity_type}</Badge></td>
                <td className="px-4 py-3 font-mono text-[10px] text-stone">{JSON.stringify(l.changes_json)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

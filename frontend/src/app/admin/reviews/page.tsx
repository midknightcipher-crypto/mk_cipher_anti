"use client";

import { useCallback, useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ApiClientError, apiFetch } from "@/lib/api-client";

interface ReviewRow {
  id: string;
  product_name: string;
  user_email: string;
  rating: number;
  title: string | null;
  body: string | null;
  is_verified_purchase: boolean;
  status: string;
}

export default function AdminReviewsPage() {
  const [items, setItems] = useState<ReviewRow[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    const qs = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : "";
    try {
      const res = await apiFetch<{ items: ReviewRow[] }>(`/admin/reviews${qs}`);
      setItems(res.items);
    } catch (e) {
      setError(e instanceof ApiClientError ? e.message : "Failed to load reviews.");
    }
  }, [statusFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  const moderate = async (id: string, status: "approved" | "rejected") => {
    setError(null);
    setMsg(null);
    setBusyId(id);
    try {
      await apiFetch(`/admin/reviews/${id}`, { method: "PATCH", body: JSON.stringify({ status }) });
      setMsg(`Review marked ${status}.`);
      await load();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not moderate review.");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-display text-3xl text-obsidian">Review Moderation</h2>
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="h-10 border border-input bg-white px-3 text-xs">
          <option value="">All Statuses</option>
          <option value="pending">Pending</option>
          <option value="approved">Approved</option>
          <option value="rejected">Rejected</option>
        </select>
      </div>
      {msg ? <p className="border border-obsidian/30 bg-white p-3 text-xs text-obsidian">{msg}</p> : null}
      {error ? <p className="border border-destructive/40 bg-white p-3 text-xs text-destructive">{error}</p> : null}

      <ul className="space-y-3">
        {items.length === 0 ? (
          <li className="border border-hairline bg-white p-8 text-center text-xs text-stone">No reviews found.</li>
        ) : items.map((r) => (
          <li key={r.id} className="border border-hairline bg-white p-5 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="font-medium text-obsidian">{r.product_name} — {r.rating}/5 ★</p>
                <p className="text-stone">{r.user_email} {r.is_verified_purchase ? "· Verified Purchase" : ""}</p>
              </div>
              <Badge variant="outline">{r.status}</Badge>
            </div>
            {r.title ? <p className="mt-2 font-medium">{r.title}</p> : null}
            {r.body ? <p className="mt-1 text-stone">{r.body}</p> : null}
            <div className="mt-3 flex gap-2">
              <Button size="sm" disabled={busyId === r.id} onClick={() => void moderate(r.id, "approved")}>Approve</Button>
              <Button size="sm" variant="outline" disabled={busyId === r.id} onClick={() => void moderate(r.id, "rejected")}>Reject</Button>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

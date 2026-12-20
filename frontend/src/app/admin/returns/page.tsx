"use client";

import { useCallback, useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ApiClientError, apiFetch } from "@/lib/api-client";

interface ReturnRow {
  id: string;
  return_number: string;
  order_number: string;
  customer_email: string | null;
  request_type: string;
  status: string;
  inspection_status: string;
  reason: string;
  customer_notes: string | null;
  admin_notes: string | null;
  supporting_image_urls: string[];
}

export default function AdminReturnsPage() {
  const [items, setItems] = useState<ReturnRow[]>([]);
  const [noteMap, setNoteMap] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const res = await apiFetch<{ items: ReturnRow[] }>("/admin/returns");
      setItems(res.items);
    } catch (e) {
      setError(e instanceof ApiClientError ? e.message : "Failed to load returns.");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const updateReturn = async (
    id: string,
    body: { status: string; inspection_status?: string; restock_items?: boolean },
  ) => {
    setError(null);
    setMsg(null);
    try {
      await apiFetch(`/admin/returns/${id}`, {
        method: "PATCH",
        body: JSON.stringify({
          ...body,
          admin_notes: noteMap[id]?.trim() || undefined,
        }),
      });
      setMsg("Return updated and customer notified.");
      await load();
    } catch (e) {
      setError(e instanceof ApiClientError ? e.message : "Update failed.");
    }
  };

  const triggerRefund = async (r: ReturnRow) => {
    if (
      !window.confirm(
        `Initiate Stripe/order refund for return #${r.return_number} (Order #${r.order_number})?`,
      )
    ) {
      return;
    }
    setError(null);
    setMsg(null);
    try {
      await apiFetch(`/admin/returns/${r.id}/refund`, {
        method: "POST",
        body: JSON.stringify({ reason: noteMap[r.id]?.trim() || `Refund for #${r.return_number}` }),
      });
      setMsg(`Refund initiated for #${r.return_number}.`);
      await load();
    } catch (e) {
      setError(e instanceof ApiClientError ? e.message : "Refund rejected.");
    }
  };

  return (
    <div className="space-y-6">
      <h2 className="font-display text-3xl text-obsidian">Returns &amp; Exchanges Management</h2>
      {error ? (
        <p className="border border-destructive/40 bg-white p-3 text-xs text-destructive">{error}</p>
      ) : null}
      {msg ? (
        <p className="border border-obsidian/30 bg-white p-3 text-xs text-obsidian">{msg}</p>
      ) : null}

      <ul className="space-y-4">
        {items.length === 0 ? (
          <li className="border border-hairline bg-white p-8 text-center text-xs text-stone">
            No return or exchange requests yet.
          </li>
        ) : (
          items.map((r) => (
            <li key={r.id} className="space-y-3 border border-hairline bg-white p-5 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-hairline pb-3">
                <div>
                  <p className="font-medium text-obsidian">
                    #{r.return_number} —{" "}
                    <span className="uppercase text-stone">{r.request_type}</span> (Order #
                    {r.order_number})
                  </p>
                  <p className="text-stone">
                    {r.customer_email ?? "Guest"} · {r.reason}
                  </p>
                </div>
                <div className="flex gap-2">
                  <Badge variant="outline">Inspection: {r.inspection_status}</Badge>
                  <Badge>{r.status.replace(/_/g, " ")}</Badge>
                </div>
              </div>
              {r.customer_notes ? <p className="text-stone">{r.customer_notes}</p> : null}
              <Input
                placeholder="Internal / customer update note..."
                value={noteMap[r.id] ?? r.admin_notes ?? ""}
                onChange={(e) => setNoteMap((p) => ({ ...p, [r.id]: e.target.value }))}
              />
              <div className="flex flex-wrap gap-2">
                <Button size="sm" variant="outline" onClick={() => void updateReturn(r.id, { status: "approved" })}>
                  Approve
                </Button>
                <Button size="sm" variant="outline" onClick={() => void updateReturn(r.id, { status: "rejected" })} className="text-destructive">
                  Reject
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    void updateReturn(r.id, {
                      status: "received",
                      inspection_status: "passed",
                      restock_items: true,
                    })
                  }
                >
                  Mark Received &amp; Pass Inspection (+Restock)
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    void updateReturn(r.id, { status: "received", inspection_status: "failed" })
                  }
                >
                  Fail Inspection
                </Button>
                {r.request_type === "return" &&
                (r.status === "approved" || r.status === "received") ? (
                  <Button size="sm" onClick={() => void triggerRefund(r)}>
                    Initiate Refund
                  </Button>
                ) : null}
              </div>
            </li>
          ))
        )}
      </ul>
    </div>
  );
}

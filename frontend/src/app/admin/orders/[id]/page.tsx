"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import { formatMoney } from "@/lib/format";
import type { OrderDetail } from "@/types/order";

export default function AdminOrderDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [order, setOrder] = useState<OrderDetail | null>(null);
  const [toStatus, setToStatus] = useState("processing");
  const [note, setNote] = useState("");
  const [refundReason, setRefundReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setOrder(await apiFetch<OrderDetail>(`/admin/orders/${id}`));
    } catch (e) {
      setError(e instanceof ApiClientError ? e.message : "Failed to load order.");
    }
  }, [id]);

  useEffect(() => {
    void load();
  }, [load]);

  const updateStatus = async () => {
    setError(null);
    setMsg(null);
    try {
      const updated = await apiFetch<OrderDetail>(`/admin/orders/${id}/status`, {
        method: "PATCH",
        body: JSON.stringify({ to_status: toStatus, note: note.trim() || null }),
      });
      setOrder(updated);
      setNote("");
      setMsg(`Order transitioned to ${updated.status}.`);
    } catch (e) {
      setError(e instanceof ApiClientError ? e.message : "Transition rejected.");
    }
  };

  const issueRefund = async () => {
    if (!order) return;
    if (!window.confirm(`Issue full refund for #${order.order_number}?`)) return;
    setError(null);
    setMsg(null);
    try {
      await apiFetch(`/admin/orders/${id}/refunds`, {
        method: "POST",
        body: JSON.stringify({ reason: refundReason.trim() || "Admin-initiated refund" }),
      });
      setMsg("Refund initiated cleanly.");
      await load();
    } catch (e) {
      setError(e instanceof ApiClientError ? e.message : "Refund failed.");
    }
  };

  if (!order) return <p className="text-xs text-stone">{error ?? "Loading order..."}</p>;

  return (
    <div className="space-y-6">
      <Link href="/admin/orders" className="text-[11px] uppercase tracking-nav text-stone underline">← All Orders</Link>
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-hairline pb-4">
        <div>
          <h2 className="font-display text-3xl text-obsidian">#{order.order_number}</h2>
          <p className="text-xs text-stone">{order.guest_email ?? "Registered Customer"}</p>
        </div>
        <div className="flex gap-2">
          <Badge variant="outline">{order.status.replace(/_/g, " ")}</Badge>
          <Badge variant={order.payment_status === "paid" ? "default" : "outline"}>Payment: {order.payment_status}</Badge>
        </div>
      </div>

      {error ? <p className="border border-destructive/40 bg-white p-3 text-xs text-destructive">{error}</p> : null}
      {msg ? <p className="border border-obsidian/30 bg-white p-3 text-xs text-obsidian">{msg}</p> : null}

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="space-y-3 border border-hairline bg-white p-5">
          <h3 className="text-xs font-medium uppercase tracking-nav text-obsidian">Transition Status</h3>
          <div className="flex gap-2">
            <select value={toStatus} onChange={(e) => setToStatus(e.target.value)} className="h-10 border border-input bg-white px-3 text-xs">
              <option value="confirmed">Confirmed</option>
              <option value="processing">Processing</option>
              <option value="shipped">Shipped</option>
              <option value="delivered">Delivered</option>
              <option value="cancelled">Cancelled</option>
            </select>
            <Input placeholder="Optional note" value={note} onChange={(e) => setNote(e.target.value)} />
            <Button onClick={() => void updateStatus()}>Update</Button>
          </div>
          {order.payment_status === "paid" ? (
            <div className="flex gap-2 border-t border-hairline pt-3">
              <Input placeholder="Refund reason" value={refundReason} onChange={(e) => setRefundReason(e.target.value)} />
              <Button variant="outline" onClick={() => void issueRefund()} className="text-destructive">Full Refund</Button>
            </div>
          ) : null}
        </section>

        <section className="space-y-2 border border-hairline bg-white p-5 text-xs">
          <h3 className="text-xs font-medium uppercase tracking-nav text-obsidian">Order Items</h3>
          {order.items.map((it) => (
            <div key={it.id} className="flex justify-between border-b border-hairline py-2">
              <span>{it.product_name_snapshot} ({it.size_snapshot}) × {it.quantity}</span>
              <span>{formatMoney(it.line_total_minor, order.currency)}</span>
            </div>
          ))}
          <div className="flex justify-between pt-2 text-sm font-medium">
            <span>Total</span>
            <span>{formatMoney(order.total_minor, order.currency)}</span>
          </div>
        </section>
      </div>
    </div>
  );
}

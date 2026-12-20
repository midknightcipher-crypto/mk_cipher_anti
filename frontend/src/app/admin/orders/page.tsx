"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import { formatMoney } from "@/lib/format";

interface OrderRow {
  id: string;
  order_number: string;
  customer_email: string;
  status: string;
  payment_status: string;
  total_minor: number;
  currency: string;
  item_count: number;
  created_at: string;
}

export default function AdminOrdersPage() {
  const [items, setItems] = useState<OrderRow[]>([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [sortBy, setSortBy] = useState("newest");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    const params = new URLSearchParams({ sort_by: sortBy });
    if (search.trim()) params.set("search", search.trim());
    if (statusFilter) params.set("status", statusFilter);
    try {
      const res = await apiFetch<{ items: OrderRow[] }>(`/admin/orders?${params.toString()}`);
      setItems(res.items);
    } catch (e) {
      setError(e instanceof ApiClientError ? e.message : "Failed to load orders.");
    }
  }, [search, sortBy, statusFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="space-y-6">
      <h2 className="font-display text-3xl text-obsidian">Order Management</h2>
      {error ? <p className="border border-destructive/40 bg-white p-3 text-xs text-destructive">{error}</p> : null}

      <div className="flex flex-wrap items-center gap-3">
        <Input placeholder="Search order # or email..." value={search} onChange={(e) => setSearch(e.target.value)} className="max-w-xs" />
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="h-10 border border-input bg-white px-3 text-xs">
          <option value="">All Statuses</option>
          <option value="pending_payment">Pending Payment</option>
          <option value="confirmed">Confirmed</option>
          <option value="processing">Processing</option>
          <option value="shipped">Shipped</option>
          <option value="delivered">Delivered</option>
          <option value="cancelled">Cancelled</option>
          <option value="refunded">Refunded</option>
        </select>
        <select value={sortBy} onChange={(e) => setSortBy(e.target.value)} className="h-10 border border-input bg-white px-3 text-xs">
          <option value="newest">Newest First</option>
          <option value="oldest">Oldest First</option>
          <option value="total_desc">Total High–Low</option>
          <option value="total_asc">Total Low–High</option>
        </select>
        <Button variant="outline" size="sm" onClick={() => void load()}>Refresh</Button>
      </div>

      <div className="overflow-x-auto border border-hairline bg-white">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-hairline bg-alabaster text-[10px] uppercase tracking-nav text-stone">
            <tr>
              <th className="px-4 py-3">Order</th>
              <th className="px-4 py-3">Customer</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Payment</th>
              <th className="px-4 py-3">Total</th>
              <th className="px-4 py-3 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-hairline">
            {items.length === 0 ? (
              <tr><td colSpan={6} className="px-4 py-8 text-center text-stone">No orders match filters.</td></tr>
            ) : items.map((o) => (
              <tr key={o.id}>
                <td className="px-4 py-3 font-medium text-obsidian">#{o.order_number}</td>
                <td className="px-4 py-3 text-stone">{o.customer_email}</td>
                <td className="px-4 py-3"><Badge variant="outline">{o.status.replace(/_/g, " ")}</Badge></td>
                <td className="px-4 py-3"><Badge variant={o.payment_status === "paid" ? "default" : "outline"}>{o.payment_status}</Badge></td>
                <td className="px-4 py-3 font-medium">{formatMoney(o.total_minor, o.currency)}</td>
                <td className="px-4 py-3 text-right">
                  <Link href={`/admin/orders/${o.id}`} className="uppercase tracking-nav text-obsidian underline">Manage</Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

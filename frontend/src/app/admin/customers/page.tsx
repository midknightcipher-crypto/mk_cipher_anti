"use client";

import { useCallback, useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import { formatMoney } from "@/lib/format";

interface CustomerRow {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  is_active: boolean;
  is_email_verified: boolean;
  order_count: number;
  total_spent_minor: number;
  roles: string[];
  created_at: string;
}

export default function AdminCustomersPage() {
  const [items, setItems] = useState<CustomerRow[]>([]);
  const [search, setSearch] = useState("");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    const qs = search.trim() ? `?search=${encodeURIComponent(search.trim())}` : "";
    try {
      const res = await apiFetch<{ items: CustomerRow[] }>(`/admin/customers${qs}`);
      setItems(res.items);
    } catch (e) {
      setError(e instanceof ApiClientError ? e.message : "Failed to load customers.");
    }
  }, [search]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="space-y-6">
      <h2 className="font-display text-3xl text-obsidian">Customers</h2>
      {error ? <p className="border border-destructive/40 bg-white p-3 text-xs text-destructive">{error}</p> : null}
      <Input placeholder="Search name or email..." value={search} onChange={(e) => setSearch(e.target.value)} className="max-w-xs" />

      <div className="overflow-x-auto border border-hairline bg-white">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-hairline bg-alabaster text-[10px] uppercase tracking-nav text-stone">
            <tr>
              <th className="px-4 py-3">Customer</th>
              <th className="px-4 py-3">Roles</th>
              <th className="px-4 py-3">Orders</th>
              <th className="px-4 py-3">Lifetime Spend</th>
              <th className="px-4 py-3">Joined</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-hairline">
            {items.map((c) => (
              <tr key={c.id}>
                <td className="px-4 py-3">
                  <p className="font-medium text-obsidian">{c.first_name} {c.last_name}</p>
                  <p className="text-stone">{c.email}</p>
                </td>
                <td className="px-4 py-3">
                  {c.roles.map((r) => <Badge key={r} variant="outline" className="mr-1">{r}</Badge>)}
                </td>
                <td className="px-4 py-3">{c.order_count}</td>
                <td className="px-4 py-3 font-medium">{formatMoney(c.total_spent_minor, "INR")}</td>
                <td className="px-4 py-3 text-stone">{new Date(c.created_at).toLocaleDateString("en-IN")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

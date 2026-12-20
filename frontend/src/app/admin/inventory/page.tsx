"use client";

import { useCallback, useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ApiClientError, apiFetch } from "@/lib/api-client";

interface InventoryRow {
  variant_id: string;
  product_name: string;
  sku: string;
  color_name: string;
  size_code: string;
  quantity_on_hand: number;
  quantity_reserved: number;
  available: number;
  low_stock_threshold: number;
  is_low_stock: boolean;
}

interface MovementRow {
  id: string;
  sku: string;
  product_name: string;
  movement_type: string;
  quantity_delta: number;
  quantity_before: number;
  quantity_after: number;
  reason: string | null;
  created_at: string;
}

export default function AdminInventoryPage() {
  const [items, setItems] = useState<InventoryRow[]>([]);
  const [movements, setMovements] = useState<MovementRow[]>([]);
  const [search, setSearch] = useState("");
  const [lowOnly, setLowOnly] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [deltaMap, setDeltaMap] = useState<Record<string, string>>({});

  const load = useCallback(async () => {
    setError(null);
    const params = new URLSearchParams();
    if (search.trim()) params.set("search", search.trim());
    if (lowOnly) params.set("low_stock_only", "true");
    try {
      const [invRes, movRes] = await Promise.all([
        apiFetch<{ items: InventoryRow[] }>(`/admin/inventory?${params.toString()}`),
        apiFetch<{ items: MovementRow[] }>("/admin/inventory/movements?page_size=20"),
      ]);
      setItems(invRes.items);
      setMovements(movRes.items);
    } catch (e) {
      setError(e instanceof ApiClientError ? e.message : "Failed to load inventory.");
    }
  }, [lowOnly, search]);

  useEffect(() => {
    void load();
  }, [load]);

  const adjust = async (variantId: string) => {
    const raw = Number(deltaMap[variantId] || 0);
    if (!raw || Number.isNaN(raw)) return;
    setError(null);
    setMsg(null);
    try {
      await apiFetch(`/admin/inventory/${variantId}/adjust`, {
        method: "POST",
        body: JSON.stringify({
          quantity_delta: raw,
          movement_type: raw > 0 ? "purchase" : "adjustment",
          reason: `Manual stock adjustment (${raw > 0 ? "+" : ""}${raw}) via admin console`,
        }),
      });
      setDeltaMap((p) => ({ ...p, [variantId]: "" }));
      setMsg(`Inventory adjusted by ${raw > 0 ? "+" : ""}${raw}.`);
      await load();
    } catch (e) {
      setError(e instanceof ApiClientError ? e.message : "Adjustment failed.");
    }
  };

  return (
    <div className="space-y-6">
      <h2 className="font-display text-3xl text-obsidian">Inventory Management</h2>
      {msg ? <p className="border border-obsidian/30 bg-white p-3 text-xs text-obsidian">{msg}</p> : null}
      {error ? <p className="border border-destructive/40 bg-white p-3 text-xs text-destructive">{error}</p> : null}

      <div className="flex flex-wrap items-center gap-3">
        <Input placeholder="Search product or SKU..." value={search} onChange={(e) => setSearch(e.target.value)} className="max-w-xs" />
        <label className="flex items-center gap-2 text-xs text-obsidian">
          <input type="checkbox" checked={lowOnly} onChange={(e) => setLowOnly(e.target.checked)} />
          Low-stock only
        </label>
        <Button variant="outline" size="sm" onClick={() => void load()}>Refresh</Button>
      </div>

      <div className="overflow-x-auto border border-hairline bg-white">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-hairline bg-alabaster text-[10px] uppercase tracking-nav text-stone">
            <tr>
              <th className="px-4 py-3">Product / SKU</th>
              <th className="px-4 py-3">Variant</th>
              <th className="px-4 py-3">On Hand</th>
              <th className="px-4 py-3">Reserved</th>
              <th className="px-4 py-3">Available</th>
              <th className="px-4 py-3 text-right">Adjust (+/-)</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-hairline">
            {items.map((row) => (
              <tr key={row.variant_id}>
                <td className="px-4 py-3">
                  <p className="font-medium text-obsidian">{row.product_name}</p>
                  <p className="font-mono text-[10px] text-stone">{row.sku}</p>
                </td>
                <td className="px-4 py-3">{row.color_name} / {row.size_code}</td>
                <td className="px-4 py-3">{row.quantity_on_hand}</td>
                <td className="px-4 py-3">{row.quantity_reserved}</td>
                <td className="px-4 py-3">
                  <Badge variant={row.is_low_stock ? "outline" : "default"}>
                    {row.available}
                  </Badge>
                </td>
                <td className="px-4 py-3">
                  <div className="flex justify-end gap-1.5">
                    <Input
                      type="number"
                      className="h-8 w-20"
                      placeholder="+5"
                      value={deltaMap[row.variant_id] ?? ""}
                      onChange={(e) => setDeltaMap((p) => ({ ...p, [row.variant_id]: e.target.value }))}
                    />
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={!deltaMap[row.variant_id]?.trim() || Number(deltaMap[row.variant_id]) === 0}
                      onClick={() => void adjust(row.variant_id)}
                    >
                      Apply
                    </Button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <section className="border border-hairline bg-white p-5">
        <h3 className="mb-3 border-b border-hairline pb-2 text-xs font-medium uppercase tracking-nav text-obsidian">
          Recent Stock Movements
        </h3>
        <ul className="divide-y divide-hairline text-xs">
          {movements.map((m) => (
            <li key={m.id} className="flex flex-wrap justify-between gap-2 py-2">
              <span>
                <strong>{m.sku}</strong> ({m.movement_type}): {m.quantity_delta > 0 ? `+${m.quantity_delta}` : m.quantity_delta} ({m.quantity_before} → {m.quantity_after}) — {m.reason}
              </span>
              <span className="text-[10px] text-stone">{new Date(m.created_at).toLocaleString("en-IN")}</span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

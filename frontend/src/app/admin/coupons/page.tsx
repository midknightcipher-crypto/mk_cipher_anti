"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError, apiFetch } from "@/lib/api-client";

interface CouponRow {
  id: string;
  code: string;
  title: string;
  discount_type: string;
  discount_value: number;
  min_order_amount_minor: number;
  used_count: number;
  is_active: boolean;
}

export default function AdminCouponsPage() {
  const [items, setItems] = useState<CouponRow[]>([]);
  const [code, setCode] = useState("");
  const [title, setTitle] = useState("");
  const [dtype, setDtype] = useState<"percentage" | "fixed_amount" | "free_shipping">("percentage");
  const [dval, setDval] = useState("1000");
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const res = await apiFetch<{ items: CouponRow[] }>("/admin/coupons");
      setItems(res.items);
    } catch (e) {
      setError(e instanceof ApiClientError ? e.message : "Failed to load coupons.");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setMsg(null);
    try {
      await apiFetch("/admin/coupons", {
        method: "POST",
        body: JSON.stringify({
          code: code.trim().toUpperCase(),
          title: title.trim(),
          discount_type: dtype,
          discount_value: Number(dval) || 0,
        }),
      });
      setMsg(`Coupon ${code.trim().toUpperCase()} created.`);
      setCode("");
      setTitle("");
      await load();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not create coupon.");
    }
  };

  const toggle = async (c: CouponRow) => {
    setError(null);
    setMsg(null);
    setBusyId(c.id);
    try {
      await apiFetch(`/admin/coupons/${c.id}`, {
        method: "PATCH",
        body: JSON.stringify({ is_active: !c.is_active }),
      });
      setMsg(`Coupon ${c.code} ${c.is_active ? "disabled" : "enabled"}.`);
      await load();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not update coupon.");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-6">
      <h2 className="font-display text-3xl text-obsidian">Coupons</h2>
      {msg ? <p className="border border-obsidian/30 bg-white p-3 text-xs text-obsidian">{msg}</p> : null}
      {error ? <p className="border border-destructive/40 bg-white p-3 text-xs text-destructive">{error}</p> : null}

      <form onSubmit={handleCreate} className="grid gap-3 border border-hairline bg-white p-5 sm:grid-cols-12 sm:items-end">
        <div className="sm:col-span-2">
          <Label>Code</Label>
          <Input required value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} placeholder="SAVE15" />
        </div>
        <div className="sm:col-span-3">
          <Label>Title</Label>
          <Input required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="15% Off" />
        </div>
        <div className="sm:col-span-3">
          <Label>Type</Label>
          <select value={dtype} onChange={(e) => setDtype(e.target.value as typeof dtype)} className="flex h-10 w-full border border-input bg-white px-3 text-xs">
            <option value="percentage">Percentage (bps, 1000=10%)</option>
            <option value="fixed_amount">Fixed (paise)</option>
            <option value="free_shipping">Free Shipping</option>
          </select>
        </div>
        <div className="sm:col-span-2">
          <Label>Value</Label>
          <Input type="number" min={0} value={dval} onChange={(e) => setDval(e.target.value)} />
        </div>
        <Button type="submit" className="sm:col-span-2">Create</Button>
      </form>

      <div className="overflow-x-auto border border-hairline bg-white">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-hairline bg-alabaster text-[10px] uppercase tracking-nav text-stone">
            <tr>
              <th className="px-4 py-3">Code</th>
              <th className="px-4 py-3">Type</th>
              <th className="px-4 py-3">Value</th>
              <th className="px-4 py-3">Used</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-hairline">
            {items.map((c) => (
              <tr key={c.id}>
                <td className="px-4 py-3 font-mono font-medium">{c.code}</td>
                <td className="px-4 py-3">{c.discount_type}</td>
                <td className="px-4 py-3">{c.discount_value}</td>
                <td className="px-4 py-3">{c.used_count}</td>
                <td className="px-4 py-3"><Badge variant={c.is_active ? "default" : "outline"}>{c.is_active ? "Active" : "Inactive"}</Badge></td>
                <td className="px-4 py-3 text-right">
                  <Button variant="outline" size="sm" disabled={busyId === c.id} onClick={() => void toggle(c)}>{c.is_active ? "Disable" : "Enable"}</Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

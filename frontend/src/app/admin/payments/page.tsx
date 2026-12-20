"use client";

import { useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { apiFetch } from "@/lib/api-client";
import { formatMoney } from "@/lib/format";

interface PayRow {
  id: string;
  order_number: string;
  provider: string;
  provider_payment_intent_id: string | null;
  amount_minor: number;
  currency: string;
  status: string;
  created_at: string;
}

interface RefundRow {
  id: string;
  order_number: string;
  provider: string;
  provider_refund_id: string | null;
  amount_minor: number;
  currency: string;
  status: string;
  reason: string | null;
}

export default function AdminPaymentsPage() {
  const [payments, setPayments] = useState<PayRow[]>([]);
  const [refunds, setRefunds] = useState<RefundRow[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void Promise.all([
      apiFetch<{ items: PayRow[] }>("/admin/payments"),
      apiFetch<{ items: RefundRow[] }>("/admin/refunds"),
    ])
      .then(([p, r]) => {
        setPayments(p.items);
        setRefunds(r.items);
      })
      .catch((e) => setError(e instanceof Error ? e.message : "Access denied or failed."));
  }, []);

  return (
    <div className="space-y-8">
      <h2 className="font-display text-3xl text-obsidian">Payments &amp; Refunds</h2>
      {error ? <p className="border border-destructive/40 bg-white p-3 text-xs text-destructive">{error}</p> : null}

      <section className="overflow-x-auto border border-hairline bg-white">
        <h3 className="border-b border-hairline px-4 py-3 text-xs font-medium uppercase tracking-nav text-obsidian">Payments</h3>
        <table className="w-full text-left text-xs">
          <thead className="border-b border-hairline bg-alabaster text-[10px] uppercase tracking-nav text-stone">
            <tr>
              <th className="px-4 py-3">Order</th>
              <th className="px-4 py-3">Provider</th>
              <th className="px-4 py-3">Reference</th>
              <th className="px-4 py-3">Amount</th>
              <th className="px-4 py-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-hairline">
            {payments.map((p) => (
              <tr key={p.id}>
                <td className="px-4 py-3 font-medium">#{p.order_number}</td>
                <td className="px-4 py-3 uppercase">{p.provider}</td>
                <td className="px-4 py-3 font-mono text-[10px] text-stone">{p.provider_payment_intent_id ?? "—"}</td>
                <td className="px-4 py-3">{formatMoney(p.amount_minor, p.currency)}</td>
                <td className="px-4 py-3"><Badge variant={p.status === "succeeded" ? "default" : "outline"}>{p.status}</Badge></td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="overflow-x-auto border border-hairline bg-white">
        <h3 className="border-b border-hairline px-4 py-3 text-xs font-medium uppercase tracking-nav text-obsidian">Refunds</h3>
        <table className="w-full text-left text-xs">
          <thead className="border-b border-hairline bg-alabaster text-[10px] uppercase tracking-nav text-stone">
            <tr>
              <th className="px-4 py-3">Order</th>
              <th className="px-4 py-3">Provider Refund ID</th>
              <th className="px-4 py-3">Amount</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Reason</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-hairline">
            {refunds.length === 0 ? (
              <tr><td colSpan={5} className="px-4 py-6 text-center text-stone">No refunds issued.</td></tr>
            ) : refunds.map((r) => (
              <tr key={r.id}>
                <td className="px-4 py-3 font-medium">#{r.order_number}</td>
                <td className="px-4 py-3 font-mono text-[10px] text-stone">{r.provider_refund_id ?? "manual"}</td>
                <td className="px-4 py-3">{formatMoney(r.amount_minor, r.currency)}</td>
                <td className="px-4 py-3"><Badge variant="outline">{r.status}</Badge></td>
                <td className="px-4 py-3 text-stone">{r.reason ?? "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}

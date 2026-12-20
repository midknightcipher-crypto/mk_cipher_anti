"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { AlertTriangle, CheckCircle2, Clock, IndianRupee, ShoppingBag, Users } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { apiFetch } from "@/lib/api-client";
import { formatMoney } from "@/lib/format";

interface DashboardAnalytics {
  currency: string;
  total_sales_minor: number;
  total_orders: number;
  pending_orders: number;
  delivered_orders: number;
  new_customers_30d: number;
  low_stock_count: number;
  revenue_trend: { date: string; revenue_minor: number; order_count: number }[];
  best_sellers: {
    product_id: string | null;
    product_name: string;
    sku: string;
    units_sold: number;
    revenue_minor: number;
  }[];
  low_stock_products: {
    variant_id: string;
    product_name: string;
    sku: string;
    color_name: string;
    size_code: string;
    available: number;
    low_stock_threshold: number;
  }[];
  recent_orders: {
    id: string;
    order_number: string;
    customer_label: string;
    status: string;
    payment_status: string;
    total_minor: number;
    currency: string;
    created_at: string;
  }[];
  new_customers: { id: string; email: string; full_name: string; created_at: string }[];
}

export default function AdminDashboardPage() {
  const [data, setData] = useState<DashboardAnalytics | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void apiFetch<DashboardAnalytics>("/admin/analytics/dashboard")
      .then(setData)
      .catch((e) => setError(e instanceof Error ? e.message : "Could not load analytics."));
  }, []);

  if (error) {
    return <div className="border border-destructive/40 bg-white p-6 text-xs text-destructive">{error}</div>;
  }

  if (!data) {
    return (
      <div className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[0, 1, 2, 3, 4, 5].map((i) => (
            <div key={i} className="h-28 animate-pulse bg-neutral-200" />
          ))}
        </div>
        <div className="h-64 animate-pulse bg-neutral-200" />
      </div>
    );
  }

  const maxRev = Math.max(1, ...data.revenue_trend.map((p) => p.revenue_minor));

  const kpis = [
    { label: "Total Paid Sales", value: formatMoney(data.total_sales_minor, data.currency), icon: IndianRupee },
    { label: "Total Orders", value: data.total_orders, icon: ShoppingBag },
    { label: "Pending Orders", value: data.pending_orders, icon: Clock },
    { label: "Delivered Orders", value: data.delivered_orders, icon: CheckCircle2 },
    { label: "New Customers (30d)", value: data.new_customers_30d, icon: Users },
    { label: "Low-Stock Variants", value: data.low_stock_count, icon: AlertTriangle },
  ];

  return (
    <div className="space-y-8">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {kpis.map((k) => {
          const Icon = k.icon;
          return (
            <div key={k.label} className="border border-hairline bg-white p-5">
              <div className="flex items-center justify-between text-stone">
                <span className="text-[10px] font-medium uppercase tracking-nav">{k.label}</span>
                <Icon className="h-4 w-4 text-obsidian/70" />
              </div>
              <p className="mt-3 font-display text-3xl text-obsidian">{k.value}</p>
            </div>
          );
        })}
      </div>

      {/* 14-Day Revenue Trend */}
      <section className="border border-hairline bg-white p-6">
        <div className="mb-4 flex items-center justify-between border-b border-hairline pb-3">
          <h2 className="text-xs font-medium uppercase tracking-nav text-obsidian">
            14-Day Revenue Trend (Live PostgreSQL)
          </h2>
          <span className="text-[11px] text-stone">Excludes cancelled &amp; refunded</span>
        </div>
        <div className="flex h-44 items-end gap-2 pt-4">
          {data.revenue_trend.map((pt) => {
            const pct = Math.max(pt.revenue_minor > 0 ? 8 : 2, Math.round((pt.revenue_minor / maxRev) * 100));
            return (
              <div
                key={pt.date}
                className="flex flex-1 flex-col items-center gap-1.5"
                title={`${pt.date}: ${formatMoney(pt.revenue_minor, data.currency)} (${pt.order_count} orders)`}
              >
                <div className="flex w-full flex-1 items-end justify-center">
                  <div
                    className={`w-full max-w-[36px] ${pt.revenue_minor > 0 ? "bg-obsidian" : "bg-neutral-200"}`}
                    style={{ height: `${pct}%` }}
                  />
                </div>
                <span className="text-[9px] text-stone">{pt.date.slice(5)}</span>
              </div>
            );
          })}
        </div>
      </section>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Best Sellers */}
        <section className="border border-hairline bg-white p-6">
          <h2 className="mb-4 border-b border-hairline pb-3 text-xs font-medium uppercase tracking-nav text-obsidian">
            Best-Selling Products
          </h2>
          {data.best_sellers.length === 0 ? (
            <p className="text-xs text-stone">No completed sales recorded yet.</p>
          ) : (
            <ul className="divide-y divide-hairline text-xs">
              {data.best_sellers.map((bs) => (
                <li key={`${bs.sku}`} className="flex items-center justify-between py-2.5">
                  <div>
                    <p className="font-medium text-obsidian">{bs.product_name}</p>
                    <p className="font-mono text-[10px] text-stone">{bs.sku}</p>
                  </div>
                  <div className="text-right">
                    <p className="font-medium text-obsidian">{bs.units_sold} sold</p>
                    <p className="text-stone">{formatMoney(bs.revenue_minor, data.currency)}</p>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>

        {/* Low Stock */}
        <section className="border border-hairline bg-white p-6">
          <div className="mb-4 flex items-center justify-between border-b border-hairline pb-3">
            <h2 className="text-xs font-medium uppercase tracking-nav text-obsidian">
              Low-Stock Products
            </h2>
            <Link href="/admin/inventory" className="text-[11px] uppercase tracking-nav text-obsidian underline">
              Manage
            </Link>
          </div>
          {data.low_stock_products.length === 0 ? (
            <p className="text-xs text-stone">All active variants are healthy in stock.</p>
          ) : (
            <ul className="divide-y divide-hairline text-xs">
              {data.low_stock_products.map((ls) => (
                <li key={ls.variant_id} className="flex items-center justify-between py-2.5">
                  <div>
                    <p className="font-medium text-obsidian">{ls.product_name}</p>
                    <p className="text-stone">
                      {ls.color_name} / {ls.size_code} · {ls.sku}
                    </p>
                  </div>
                  <Badge variant="outline">
                    {ls.available} left (≤ {ls.low_stock_threshold})
                  </Badge>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Recent Orders */}
        <section className="border border-hairline bg-white p-6">
          <div className="mb-4 flex items-center justify-between border-b border-hairline pb-3">
            <h2 className="text-xs font-medium uppercase tracking-nav text-obsidian">
              Recent Orders
            </h2>
            <Link href="/admin/orders" className="text-[11px] uppercase tracking-nav text-obsidian underline">
              View All
            </Link>
          </div>
          {data.recent_orders.length === 0 ? (
            <p className="text-xs text-stone">No orders placed yet.</p>
          ) : (
            <ul className="divide-y divide-hairline text-xs">
              {data.recent_orders.map((o) => (
                <li key={o.id} className="flex items-center justify-between py-2.5">
                  <div>
                    <Link href={`/admin/orders/${o.id}`} className="font-medium text-obsidian hover:underline">
                      #{o.order_number}
                    </Link>
                    <p className="text-stone">{o.customer_label}</p>
                  </div>
                  <div className="text-right">
                    <p className="font-medium text-obsidian">{formatMoney(o.total_minor, o.currency)}</p>
                    <p className="uppercase text-[10px] text-stone">{o.status.replace(/_/g, " ")}</p>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>

        {/* New Customers */}
        <section className="border border-hairline bg-white p-6">
          <div className="mb-4 flex items-center justify-between border-b border-hairline pb-3">
            <h2 className="text-xs font-medium uppercase tracking-nav text-obsidian">
              New Customers
            </h2>
            <Link href="/admin/customers" className="text-[11px] uppercase tracking-nav text-obsidian underline">
              View All
            </Link>
          </div>
          {data.new_customers.length === 0 ? (
            <p className="text-xs text-stone">No customers yet.</p>
          ) : (
            <ul className="divide-y divide-hairline text-xs">
              {data.new_customers.map((c) => (
                <li key={c.id} className="flex items-center justify-between py-2.5">
                  <div>
                    <p className="font-medium text-obsidian">{c.full_name || "Customer"}</p>
                    <p className="text-stone">{c.email}</p>
                  </div>
                  <span className="text-[10px] text-stone">
                    {new Date(c.created_at).toLocaleDateString("en-IN")}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}

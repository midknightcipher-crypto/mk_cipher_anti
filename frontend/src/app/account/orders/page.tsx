"use client";

import { useCallback, useEffect, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { Package } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import { formatMoney } from "@/lib/format";
import type { OrderListResponse } from "@/types/order";

export default function MyOrdersPage() {
  const [data, setData] = useState<OrderListResponse | null>(null);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadOrders = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<OrderListResponse>(`/orders?page=${page}&page_size=10`);
      setData(res);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not load your orders.");
    } finally {
      setLoading(false);
    }
  }, [page]);

  useEffect(() => {
    void loadOrders();
  }, [loadOrders]);

  return (
    <div className="space-y-6">
      <div className="border-b border-hairline pb-4">
        <h2 className="font-display text-3xl font-normal text-obsidian">My Orders</h2>
        <p className="mt-1 text-sm text-stone">
          Track status updates, payment state, and full history of your MIDKNIGHT CIPHER orders.
        </p>
      </div>

      {error ? (
        <div className="border border-destructive/40 bg-white px-4 py-3 text-xs text-destructive">
          {error}
        </div>
      ) : null}

      {loading ? (
        <div className="space-y-4">
          {[0, 1].map((i) => (
            <div key={i} className="h-28 animate-pulse bg-neutral-200" />
          ))}
        </div>
      ) : !data || data.items.length === 0 ? (
        <div className="border border-hairline bg-white px-6 py-16 text-center">
          <Package className="mx-auto mb-4 h-8 w-8 text-stone" strokeWidth={1.25} />
          <p className="font-display text-2xl text-obsidian">No orders yet</p>
          <p className="mt-2 text-sm text-stone">
            Your placed orders and status timelines will appear here.
          </p>
          <Link href="/categories" className="mt-6 inline-block">
            <Button variant="outline">Explore Catalog</Button>
          </Link>
        </div>
      ) : (
        <div className="space-y-4">
          {data.items.map((ord) => (
            <Link
              key={ord.id}
              href={`/orders/${encodeURIComponent(ord.order_number)}`}
              className="flex flex-col justify-between gap-4 border border-hairline bg-white p-5 transition-colors hover:border-obsidian sm:flex-row sm:items-center"
            >
              <div className="flex items-center gap-4">
                <div className="relative h-16 w-14 shrink-0 overflow-hidden bg-[#EFEFEB]">
                  {ord.primary_image_url ? (
                    <Image
                      src={ord.primary_image_url}
                      alt={ord.order_number}
                      fill
                      sizes="56px"
                      className="object-cover"
                    />
                  ) : null}
                </div>
                <div>
                  <p className="text-sm font-medium text-obsidian">#{ord.order_number}</p>
                  <p className="mt-0.5 text-xs text-stone">
                    {new Date(ord.created_at).toLocaleDateString("en-IN")} · {ord.item_count}{" "}
                    {ord.item_count === 1 ? "item" : "items"}
                  </p>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    <Badge variant="outline">{ord.status.replace(/_/g, " ")}</Badge>
                    <Badge variant={ord.payment_status === "paid" ? "default" : "outline"}>
                      Payment: {ord.payment_status.replace(/_/g, " ")}
                    </Badge>
                  </div>
                </div>
              </div>

              <div className="text-left sm:text-right">
                <p className="text-base font-medium text-obsidian">
                  {formatMoney(ord.total_minor, ord.currency)}
                </p>
                <p className="mt-1 text-[11px] uppercase tracking-nav text-stone underline underline-offset-4">
                  View Details
                </p>
              </div>
            </Link>
          ))}

          {data.meta.total_pages > 1 ? (
            <div className="flex items-center justify-between pt-4 text-xs text-stone">
              <span>
                Page {data.meta.page} of {data.meta.total_pages}
              </span>
              <div className="flex gap-2">
                <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
                  Prev
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={page >= data.meta.total_pages}
                  onClick={() => setPage((p) => p + 1)}
                >
                  Next
                </Button>
              </div>
            </div>
          ) : null}
        </div>
      )}
    </div>
  );
}

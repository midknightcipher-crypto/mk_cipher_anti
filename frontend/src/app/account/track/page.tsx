"use client";

import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import { AlertCircle, Truck } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import type { OrderListResponse } from "@/types/order";
import type { OrderTrackingResponse } from "@/types/shipping";

export default function TrackOrderPage() {
  const [orders, setOrders] = useState<OrderListResponse | null>(null);
  const [orderInput, setOrderInput] = useState("");
  const [tracking, setTracking] = useState<OrderTrackingResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void apiFetch<OrderListResponse>("/orders?page=1&page_size=20")
      .then(setOrders)
      .catch(() => null);
  }, []);

  const lookup = async (orderNumber: string) => {
    const clean = orderNumber.trim().toUpperCase();
    if (!clean) return;
    setLoading(true);
    setError(null);
    setTracking(null);
    try {
      const data = await apiFetch<OrderTrackingResponse>(
        `/orders/${encodeURIComponent(clean)}/tracking`,
      );
      setTracking(data);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not load tracking details.");
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void lookup(orderInput);
  };

  return (
    <div className="space-y-6">
      <div className="border border-hairline bg-white p-6 md:p-8">
        <h2 className="font-display text-3xl font-normal text-obsidian">Track Order</h2>
        <p className="mt-1 text-sm text-stone">
          Enter your order number or select a recent order to view courier status and timeline.
        </p>

        <form onSubmit={handleSubmit} className="mt-5 flex flex-wrap gap-3">
          <Input
            placeholder="MC-20261220-XXXXXX"
            value={orderInput}
            onChange={(e) => setOrderInput(e.target.value.toUpperCase())}
            className="max-w-sm uppercase"
          />
          <Button type="submit" disabled={loading || !orderInput.trim()} className="gap-1.5">
            <Truck className="h-4 w-4" />
            {loading ? "Tracking..." : "Track Order"}
          </Button>
        </form>

        {orders && orders.items.length > 0 ? (
          <div className="mt-5 flex flex-wrap gap-2">
            {orders.items.slice(0, 6).map((o) => (
              <button
                key={o.id}
                type="button"
                onClick={() => {
                  setOrderInput(o.order_number);
                  void lookup(o.order_number);
                }}
                className="border border-hairline px-3 py-1.5 text-[11px] font-medium text-obsidian transition-colors hover:border-obsidian"
              >
                #{o.order_number}
              </button>
            ))}
          </div>
        ) : null}
      </div>

      {error ? (
        <div className="flex items-center gap-2 border border-destructive/40 bg-white px-4 py-3 text-xs text-destructive">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {error}
        </div>
      ) : null}

      {tracking ? (
        <div className="space-y-5 border border-hairline bg-white p-6 md:p-8">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-hairline pb-4">
            <div>
              <p className="text-[11px] uppercase tracking-nav text-stone">
                Order #{tracking.order_number}
              </p>
              <p className="mt-1 font-display text-2xl text-obsidian">
                Status: {tracking.order_status.replace(/_/g, " ")}
              </p>
            </div>
            <Link href={`/orders/${encodeURIComponent(tracking.order_number)}`}>
              <Button variant="outline" size="sm">
                Full Order Details
              </Button>
            </Link>
          </div>

          {!tracking.has_shipment ? (
            <p className="text-sm text-stone">
              Your order has not been dispatched yet. Courier name, AWB number, and live tracking
              scans will appear here once shipped.
            </p>
          ) : (
            <div className="space-y-5">
              {tracking.shipments.map((sh) => (
                <div key={sh.id} className="space-y-3 border border-hairline p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                    <div>
                      <p className="font-medium uppercase text-obsidian">
                        {sh.direction === "return" ? "Return Pickup" : "Shipment"} —{" "}
                        {sh.courier_name ?? "Courier Pending"}
                      </p>
                      <p className="font-mono text-[11px] text-stone">
                        AWB: {sh.awb_code ?? "Not assigned yet"}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge variant={sh.status === "delivered" ? "default" : "outline"}>
                        {sh.status.replace(/_/g, " ")}
                      </Badge>
                      {sh.tracking_url ? (
                        <a
                          href={sh.tracking_url}
                          target="_blank"
                          rel="noreferrer"
                          className="text-[11px] uppercase tracking-nav text-obsidian underline"
                        >
                          Live Link
                        </a>
                      ) : null}
                    </div>
                  </div>
                  {sh.tracking_events.length > 0 ? (
                    <ol className="space-y-2.5 border-l border-hairline pl-4">
                      {sh.tracking_events.map((ev) => (
                        <li key={ev.id} className="relative text-xs">
                          <span className="absolute -left-[20px] top-1 h-2 w-2 rounded-full bg-obsidian" />
                          <p className="font-medium text-obsidian">{ev.status_label}</p>
                          {ev.description ? (
                            <p className="text-[11px] text-stone">{ev.description}</p>
                          ) : null}
                          <p className="text-[10px] text-stone">
                            {new Date(ev.event_timestamp).toLocaleString("en-IN")}
                            {ev.location ? ` · ${ev.location}` : ""}
                          </p>
                        </li>
                      ))}
                    </ol>
                  ) : null}
                </div>
              ))}
            </div>
          )}
        </div>
      ) : null}
    </div>
  );
}

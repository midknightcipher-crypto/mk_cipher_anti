"use client";

import { FormEvent, useState } from "react";
import Link from "next/link";
import { AlertCircle, Truck } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import type { OrderTrackingResponse } from "@/types/shipping";

export default function PublicTrackOrderPage() {
  const [orderNumber, setOrderNumber] = useState("");
  const [guestToken, setGuestToken] = useState("");
  const [tracking, setTracking] = useState<OrderTrackingResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleTrack = async (e: FormEvent) => {
    e.preventDefault();
    const clean = orderNumber.trim().toUpperCase();
    if (!clean) return;
    setLoading(true);
    setError(null);
    setTracking(null);
    const qs = guestToken.trim() ? `?token=${encodeURIComponent(guestToken.trim())}` : "";
    try {
      const data = await apiFetch<OrderTrackingResponse>(
        `/orders/${encodeURIComponent(clean)}/tracking${qs}`,
      );
      setTracking(data);
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Could not locate tracking info. Sign in or provide your guest order token.",
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="container max-w-3xl py-16 lg:py-24">
      <div className="mb-8 border-b border-hairline pb-6">
        <p className="text-[11px] font-medium uppercase tracking-[0.22em] text-stone">
          Order Fulfillment
        </p>
        <h1 className="mt-2 font-display text-4xl font-normal text-obsidian sm:text-5xl">
          Track Your Order
        </h1>
        <p className="mt-3 text-sm text-stone">
          Signed-in customers can track directly using their order number. Guests may include the
          tracking token from their order confirmation URL.
        </p>
      </div>

      <form onSubmit={handleTrack} className="space-y-4 border border-hairline bg-white p-6">
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <Label htmlFor="pub-order-num">Order Number</Label>
            <Input
              id="pub-order-num"
              required
              placeholder="MC-20261220-XXXXXX"
              value={orderNumber}
              onChange={(e) => setOrderNumber(e.target.value.toUpperCase())}
              className="uppercase"
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="pub-token">Guest Access Token (Optional)</Label>
            <Input
              id="pub-token"
              placeholder="From your confirmation link"
              value={guestToken}
              onChange={(e) => setGuestToken(e.target.value)}
            />
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <Button type="submit" disabled={loading} className="gap-1.5">
            <Truck className="h-4 w-4" />
            {loading ? "Checking..." : "Track Order"}
          </Button>
          <Link href="/account/orders" className="text-xs uppercase tracking-nav text-stone underline">
            View My Orders
          </Link>
        </div>
      </form>

      {error ? (
        <div className="mt-6 flex items-center gap-2 border border-destructive/40 bg-white px-4 py-3 text-xs text-destructive">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {error}
        </div>
      ) : null}

      {tracking ? (
        <section className="mt-8 space-y-5 border border-hairline bg-white p-6">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-hairline pb-3">
            <h2 className="font-display text-2xl text-obsidian">#{tracking.order_number}</h2>
            <Badge variant="outline">{tracking.order_status.replace(/_/g, " ")}</Badge>
          </div>
          {!tracking.has_shipment ? (
            <p className="text-sm text-stone">
              Order is being prepared for dispatch. Courier &amp; AWB tracking will appear here once
              shipped.
            </p>
          ) : (
            tracking.shipments.map((sh) => (
              <div key={sh.id} className="space-y-3 border border-hairline p-4 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="font-medium uppercase text-obsidian">
                      {sh.courier_name ?? "Courier Pending"}
                    </p>
                    <p className="font-mono text-stone">AWB: {sh.awb_code ?? "Pending"}</p>
                  </div>
                  <Badge>{sh.status.replace(/_/g, " ")}</Badge>
                </div>
                {sh.tracking_events.length > 0 ? (
                  <ol className="space-y-2 border-l border-hairline pl-4">
                    {sh.tracking_events.map((ev) => (
                      <li key={ev.id} className="relative">
                        <span className="absolute -left-[20px] top-1 h-2 w-2 rounded-full bg-obsidian" />
                        <p className="font-medium text-obsidian">{ev.status_label}</p>
                        <p className="text-[10px] text-stone">
                          {new Date(ev.event_timestamp).toLocaleString("en-IN")}
                          {ev.location ? ` · ${ev.location}` : ""}
                        </p>
                      </li>
                    ))}
                  </ol>
                ) : null}
              </div>
            ))
          )}
        </section>
      ) : null}
    </div>
  );
}

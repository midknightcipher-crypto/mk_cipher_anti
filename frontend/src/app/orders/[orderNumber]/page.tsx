"use client";

import { useCallback, useEffect, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { AlertCircle, ArrowLeft, CheckCircle2, Clock, CreditCard, Truck } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import { formatMoney } from "@/lib/format";
import type { CreateStripePaymentResponse, OrderDetail } from "@/types/order";
import type { OrderTrackingResponse } from "@/types/shipping";

export default function OrderDetailsPage() {
  const { orderNumber } = useParams<{ orderNumber: string }>();
  const searchParams = useSearchParams();
  const token = searchParams.get("token");
  const tokenQs = token ? `?token=${encodeURIComponent(token)}` : "";

  const [order, setOrder] = useState<OrderDetail | null>(null);
  const [tracking, setTracking] = useState<OrderTrackingResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [cancelling, setCancelling] = useState(false);
  const [paying, setPaying] = useState(false);

  const handleRetryPayment = async () => {
    if (!order) return;
    setPaying(true);
    setError(null);
    try {
      const session = await apiFetch<CreateStripePaymentResponse>(
        `/payments/stripe/session${tokenQs}`,
        {
          method: "POST",
          body: JSON.stringify({ order_number: order.order_number, flow: "checkout_session" }),
        },
      );
      if (session.checkout_url) {
        window.location.href = session.checkout_url;
        return;
      }
      setError("Stripe did not return a checkout URL.");
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not start Stripe payment.");
    } finally {
      setPaying(false);
    }
  };

  const loadOrder = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [data, trackData] = await Promise.all([
        apiFetch<OrderDetail>(`/orders/${encodeURIComponent(orderNumber)}${tokenQs}`),
        apiFetch<OrderTrackingResponse>(
          `/orders/${encodeURIComponent(orderNumber)}/tracking${tokenQs}`,
        ).catch(() => null),
      ]);
      setOrder(data);
      setTracking(trackData);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not load order.");
    } finally {
      setLoading(false);
    }
  }, [orderNumber, tokenQs]);

  useEffect(() => {
    void loadOrder();
  }, [loadOrder]);

  const handleCancelOrder = async () => {
    if (!order) return;
    if (
      !window.confirm(
        `Cancel order #${order.order_number}? Any reserved stock will be released immediately.`,
      )
    ) {
      return;
    }
    setCancelling(true);
    setError(null);
    try {
      const updated = await apiFetch<OrderDetail>(
        `/orders/${encodeURIComponent(order.order_number)}/cancel${tokenQs}`,
        {
          method: "POST",
          body: JSON.stringify({ reason: "Cancelled by customer from order details." }),
        },
      );
      setOrder(updated);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not cancel order.");
    } finally {
      setCancelling(false);
    }
  };

  if (loading) {
    return (
      <div className="container py-16">
        <div className="h-96 animate-pulse bg-neutral-200" />
      </div>
    );
  }

  if (!order) {
    return (
      <div className="container max-w-xl py-20 text-center">
        <p className="text-sm text-destructive">{error ?? "Order not found."}</p>
        <Link href="/account/orders" className="mt-6 inline-block">
          <Button variant="outline">Back to My Orders</Button>
        </Link>
      </div>
    );
  }

  return (
    <div className="container py-12 lg:py-16">
      <Link
        href="/account/orders"
        className="mb-6 inline-flex items-center gap-1.5 text-[11px] uppercase tracking-nav text-stone hover:text-obsidian"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        My Orders
      </Link>

      <div className="mb-8 flex flex-col justify-between gap-4 border-b border-hairline pb-6 sm:flex-row sm:items-end">
        <div>
          <p className="text-[11px] font-medium uppercase tracking-nav text-stone">Order Details</p>
          <h1 className="mt-1 font-display text-4xl font-normal text-obsidian">
            #{order.order_number}
          </h1>
          <p className="mt-1 text-xs text-stone">
            Placed on {new Date(order.created_at).toLocaleString("en-IN")}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="outline">{order.status.replace(/_/g, " ")}</Badge>
          <Badge variant={order.payment_status === "paid" ? "default" : "outline"}>
            Payment: {order.payment_status.replace(/_/g, " ")}
          </Badge>
          {order.status === "pending_payment" && order.payment_status !== "paid" ? (
            <Button
              size="sm"
              disabled={paying}
              onClick={() => void handleRetryPayment()}
              className="gap-1.5"
            >
              <CreditCard className="h-3.5 w-3.5" />
              {paying
                ? "Starting..."
                : order.payment_status === "failed"
                  ? "Retry Payment"
                  : "Pay with Stripe"}
            </Button>
          ) : null}
          {order.can_cancel ? (
            <Button
              variant="outline"
              size="sm"
              disabled={cancelling}
              onClick={() => void handleCancelOrder()}
              className="text-destructive hover:border-destructive"
            >
              {cancelling ? "Cancelling..." : "Cancel Order"}
            </Button>
          ) : null}
        </div>
      </div>

      {error ? (
        <div className="mb-6 flex items-center gap-2 border border-destructive/40 bg-white px-4 py-3 text-xs text-destructive">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {error}
        </div>
      ) : null}

      {order.payment_status === "failed" ? (
        <div className="mb-6 border border-destructive/40 bg-white px-5 py-4 text-xs text-destructive">
          Your last payment attempt failed. No funds have been falsely marked received — this order
          remains awaiting payment until verified by Stripe or cancelled.
        </div>
      ) : order.status === "pending_payment" ? (
        <div className="mb-6 border border-obsidian/25 bg-white px-5 py-4 text-xs text-obsidian">
          Awaiting payment verification. Inventory is reserved for your items.
        </div>
      ) : null}

      <div className="grid gap-10 lg:grid-cols-12">
        <div className="space-y-8 lg:col-span-8">
          {/* Items Snapshot */}
          <section className="border border-hairline bg-white p-6">
            <h2 className="mb-4 border-b border-hairline pb-3 text-xs font-medium uppercase tracking-nav text-obsidian">
              Items Ordered ({order.items.reduce((s, i) => s + i.quantity, 0)})
            </h2>
            <ul className="divide-y divide-hairline">
              {order.items.map((item) => (
                <li key={item.id} className="flex gap-4 py-4 first:pt-0">
                  <div className="relative h-24 w-20 shrink-0 overflow-hidden bg-[#EFEFEB]">
                    {item.image_url_snapshot ? (
                      <Image
                        src={item.image_url_snapshot}
                        alt={item.product_name_snapshot}
                        fill
                        sizes="80px"
                        className="object-cover"
                      />
                    ) : null}
                  </div>
                  <div className="flex flex-1 flex-col justify-between sm:flex-row">
                    <div>
                      <p className="text-sm font-medium text-obsidian">
                        {item.product_name_snapshot}
                      </p>
                      <p className="mt-1 text-xs text-stone">
                        {[item.color_snapshot, item.size_snapshot].filter(Boolean).join(" / ")} ·
                        SKU {item.sku_snapshot}
                      </p>
                      <p className="mt-1 text-xs text-stone">
                        Qty {item.quantity} × {formatMoney(item.unit_price_minor, order.currency)}
                      </p>
                    </div>
                    <p className="text-sm font-medium text-obsidian">
                      {formatMoney(item.line_total_minor, order.currency)}
                    </p>
                  </div>
                </li>
              ))}
            </ul>
          </section>

          {/* Shipment & Tracking Timeline */}
          {tracking?.has_shipment ? (
            <section className="border border-hairline bg-white p-6">
              <h2 className="mb-4 flex items-center gap-2 border-b border-hairline pb-3 text-xs font-medium uppercase tracking-nav text-obsidian">
                <Truck className="h-4 w-4" />
                Track Your Order
              </h2>
              <div className="space-y-6">
                {tracking.shipments.map((sh) => (
                  <div key={sh.id} className="space-y-3 border border-hairline p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                      <div>
                        <p className="font-medium uppercase text-obsidian">
                          {sh.direction === "return" ? "Return Shipment" : "Shipment"} —{" "}
                          {sh.courier_name ?? "Courier Pending"}
                        </p>
                        {sh.awb_code ? (
                          <p className="font-mono text-[11px] text-stone">AWB: {sh.awb_code}</p>
                        ) : null}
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
                            Track Live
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
            </section>
          ) : null}

          {/* Chronological Order Status Timeline */}
          <section className="border border-hairline bg-white p-6">
            <h2 className="mb-5 border-b border-hairline pb-3 text-xs font-medium uppercase tracking-nav text-obsidian">
              Order Status Timeline
            </h2>
            <ol className="space-y-5 border-l border-hairline pl-6">
              {order.status_history.map((event) => (
                <li key={event.id} className="relative">
                  <span className="absolute -left-[31px] top-0.5 flex h-4 w-4 items-center justify-center rounded-full bg-white">
                    {event.to_status === "cancelled" ? (
                      <AlertCircle className="h-3.5 w-3.5 text-destructive" />
                    ) : event.to_status === "pending_payment" ? (
                      <Clock className="h-3.5 w-3.5 text-stone" />
                    ) : (
                      <CheckCircle2 className="h-3.5 w-3.5 text-obsidian" />
                    )}
                  </span>
                  <p className="text-xs font-medium uppercase tracking-nav text-obsidian">
                    {event.to_status.replace(/_/g, " ")}
                  </p>
                  {event.note ? <p className="mt-0.5 text-xs text-stone">{event.note}</p> : null}
                  <time className="mt-0.5 block text-[10px] text-stone">
                    {new Date(event.created_at).toLocaleString("en-IN")}
                  </time>
                </li>
              ))}
            </ol>
          </section>
        </div>

        {/* Summary & Address Snapshots */}
        <aside className="space-y-6 lg:col-span-4">
          <div className="space-y-3 border border-hairline bg-white p-6 text-sm">
            <h2 className="border-b border-hairline pb-3 text-xs font-medium uppercase tracking-nav text-obsidian">
              Payment Summary
            </h2>
            <div className="flex justify-between">
              <span className="text-stone">Subtotal</span>
              <span>{formatMoney(order.subtotal_minor, order.currency)}</span>
            </div>
            {order.discount_minor > 0 ? (
              <div className="flex justify-between">
                <span className="text-stone">
                  Discount {order.coupon_code_snapshot ? `(${order.coupon_code_snapshot})` : ""}
                </span>
                <span>−{formatMoney(order.discount_minor, order.currency)}</span>
              </div>
            ) : null}
            <div className="flex justify-between">
              <span className="text-stone">Shipping</span>
              <span>
                {order.shipping_minor === 0
                  ? "Complimentary"
                  : formatMoney(order.shipping_minor, order.currency)}
              </span>
            </div>
            <div className="flex justify-between text-xs text-stone">
              <span>Included GST</span>
              <span>{formatMoney(order.tax_minor, order.currency)}</span>
            </div>
            <div className="flex justify-between border-t border-obsidian pt-3 font-medium">
              <span className="uppercase tracking-nav">Total</span>
              <span>{formatMoney(order.total_minor, order.currency)}</span>
            </div>
            {order.payments.length > 0 ? (
              <div className="space-y-2 border-t border-hairline pt-3 text-xs">
                <p className="font-medium uppercase tracking-nav text-obsidian">
                  Payment Attempts
                </p>
                {order.payments.map((pay) => (
                  <div key={pay.id} className="space-y-0.5 border border-hairline p-2.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium uppercase text-obsidian">{pay.provider}</span>
                      <Badge variant={pay.status === "succeeded" ? "default" : "outline"}>
                        {pay.status.replace(/_/g, " ")}
                      </Badge>
                    </div>
                    {pay.provider_payment_intent_id ? (
                      <p className="break-all font-mono text-[10px] text-stone">
                        PI: {pay.provider_payment_intent_id}
                      </p>
                    ) : null}
                    {pay.provider_charge_id ? (
                      <p className="break-all font-mono text-[10px] text-stone">
                        Charge: {pay.provider_charge_id}
                      </p>
                    ) : null}
                    {pay.failure_message ? (
                      <p className="text-[11px] text-destructive">{pay.failure_message}</p>
                    ) : null}
                  </div>
                ))}
              </div>
            ) : null}
          </div>

          <div className="space-y-2 border border-hairline bg-white p-6 text-xs">
            <h2 className="border-b border-hairline pb-2 font-medium uppercase tracking-nav text-obsidian">
              Shipping Address
            </h2>
            <p className="font-medium text-obsidian">
              {order.shipping_address_snapshot.recipient_name}
            </p>
            <p className="text-stone">{order.shipping_address_snapshot.line1}</p>
            {order.shipping_address_snapshot.line2 ? (
              <p className="text-stone">{order.shipping_address_snapshot.line2}</p>
            ) : null}
            <p className="text-stone">
              {order.shipping_address_snapshot.city}, {order.shipping_address_snapshot.state}{" "}
              {order.shipping_address_snapshot.postal_code}
            </p>
            <p className="text-stone">{order.shipping_address_snapshot.phone}</p>
          </div>

          <div className="space-y-2 border border-hairline bg-white p-6 text-xs">
            <h2 className="border-b border-hairline pb-2 font-medium uppercase tracking-nav text-obsidian">
              Billing Address
            </h2>
            <p className="font-medium text-obsidian">
              {order.billing_address_snapshot.recipient_name}
            </p>
            <p className="text-stone">{order.billing_address_snapshot.line1}</p>
            <p className="text-stone">
              {order.billing_address_snapshot.city}, {order.billing_address_snapshot.state}{" "}
              {order.billing_address_snapshot.postal_code}
            </p>
          </div>
        </aside>
      </div>
    </div>
  );
}

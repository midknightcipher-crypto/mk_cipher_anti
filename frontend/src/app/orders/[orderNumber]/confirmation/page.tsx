"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { AlertCircle, CheckCircle2, Clock } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import { formatMoney } from "@/lib/format";
import type { OrderDetail } from "@/types/order";

export default function OrderConfirmationPage() {
  const { orderNumber } = useParams<{ orderNumber: string }>();
  const searchParams = useSearchParams();
  const token = searchParams.get("token");

  const [order, setOrder] = useState<OrderDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const qs = token ? `?token=${encodeURIComponent(token)}` : "";
    void apiFetch<OrderDetail>(`/orders/${encodeURIComponent(orderNumber)}${qs}`)
      .then(setOrder)
      .catch((err) =>
        setError(err instanceof ApiClientError ? err.message : "Could not load order confirmation."),
      )
      .finally(() => setLoading(false));
  }, [orderNumber, token]);

  if (loading) {
    return (
      <div className="container max-w-3xl py-20">
        <div className="h-64 animate-pulse bg-neutral-200" />
      </div>
    );
  }

  if (error || !order) {
    return (
      <div className="container max-w-xl py-20 text-center">
        <p className="text-sm text-destructive">{error ?? "Order not found."}</p>
        <Link href="/account/orders" className="mt-6 inline-block">
          <Button variant="outline">View My Orders</Button>
        </Link>
      </div>
    );
  }

  const isPendingPayment = order.status === "pending_payment";
  const isPaymentFailed = order.payment_status === "failed";
  const tokenQs = token ? `?token=${encodeURIComponent(token)}` : "";

  return (
    <div className="container max-w-3xl py-16 lg:py-20">
      <div className="border border-hairline bg-white p-8 text-center sm:p-12">
        {isPaymentFailed ? (
          <AlertCircle className="mx-auto mb-4 h-11 w-11 text-destructive" strokeWidth={1.3} />
        ) : isPendingPayment ? (
          <Clock className="mx-auto mb-4 h-11 w-11 text-obsidian" strokeWidth={1.3} />
        ) : (
          <CheckCircle2 className="mx-auto mb-4 h-11 w-11 text-obsidian" strokeWidth={1.3} />
        )}

        <p className="text-[11px] font-medium uppercase tracking-[0.22em] text-stone">
          Order #{order.order_number}
        </p>

        <h1 className="mt-2 font-display text-4xl font-normal text-obsidian sm:text-5xl">
          {isPaymentFailed
            ? "Payment Did Not Complete"
            : isPendingPayment
              ? "Order Received — Payment Pending"
              : "Order Confirmed"}
        </h1>

        <p className="mx-auto mt-3 max-w-lg text-sm leading-relaxed text-stone">
          {isPaymentFailed
            ? "Your inventory remains reserved temporarily, and the order has not been marked paid."
            : isPendingPayment
              ? "We reserved your items in PostgreSQL. Your order will move to confirmed once payment is verified via webhook."
              : "Thank you for shopping with MIDKNIGHT CIPHER. Your Cash on Delivery order is confirmed with payment pending until delivery."}
        </p>

        <div className="mt-6 flex flex-wrap justify-center gap-2">
          <Badge variant="outline">Order: {order.status.replace(/_/g, " ")}</Badge>
          <Badge variant={order.payment_status === "paid" ? "default" : "outline"}>
            Payment: {order.payment_status.replace(/_/g, " ")}
          </Badge>
        </div>

        <div className="mt-8 grid gap-4 border-y border-hairline py-6 text-left text-xs sm:grid-cols-2">
          <div>
            <p className="mb-1 uppercase tracking-nav text-stone">Shipping Address</p>
            <p className="font-medium text-obsidian">
              {order.shipping_address_snapshot.recipient_name}
            </p>
            <p className="text-stone">
              {order.shipping_address_snapshot.line1}, {order.shipping_address_snapshot.city},{" "}
              {order.shipping_address_snapshot.state} {order.shipping_address_snapshot.postal_code}
            </p>
          </div>
          <div className="sm:text-right">
            <p className="mb-1 uppercase tracking-nav text-stone">Total Amount</p>
            <p className="font-display text-3xl text-obsidian">
              {formatMoney(order.total_minor, order.currency)}
            </p>
            <p className="text-stone">
              {order.items.reduce((sum, i) => sum + i.quantity, 0)} item(s)
            </p>
          </div>
        </div>

        <div className="mt-8 flex flex-wrap justify-center gap-3">
          {isPendingPayment ? (
            <Link href={`/orders/${encodeURIComponent(order.order_number)}/payment/failed${tokenQs}`}>
              <Button size="lg">
                {isPaymentFailed ? "Retry Payment with Stripe" : "Complete Payment with Stripe"}
              </Button>
            </Link>
          ) : null}
          <Link href={`/orders/${encodeURIComponent(order.order_number)}${tokenQs}`}>
            <Button variant={isPendingPayment ? "outline" : "default"} size="lg">
              View Order Details &amp; Timeline
            </Button>
          </Link>
          <Link href="/categories">
            <Button variant="outline" size="lg">
              Continue Shopping
            </Button>
          </Link>
        </div>
      </div>
    </div>
  );
}

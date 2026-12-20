"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { Ban, RotateCcw } from "lucide-react";

import { Button } from "@/components/ui/button";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import type { CreateStripePaymentResponse } from "@/types/order";

export default function PaymentCancelledPage() {
  const { orderNumber } = useParams<{ orderNumber: string }>();
  const searchParams = useSearchParams();
  const token = searchParams.get("token");
  const sessionId = searchParams.get("session_id");
  const tokenQs = token ? `?token=${encodeURIComponent(token)}` : "";

  const [retrying, setRetrying] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void apiFetch(`/payments/orders/${encodeURIComponent(orderNumber)}/cancel-checkout${tokenQs}`, {
      method: "POST",
      body: JSON.stringify({
        session_id: sessionId || null,
        reason: "Customer cancelled Stripe Checkout.",
      }),
    }).catch(() => null);
  }, [orderNumber, sessionId, tokenQs]);

  const handleRetry = async () => {
    setRetrying(true);
    setError(null);
    try {
      const session = await apiFetch<CreateStripePaymentResponse>(
        `/payments/stripe/session${tokenQs}`,
        {
          method: "POST",
          body: JSON.stringify({ order_number: orderNumber, flow: "checkout_session" }),
        },
      );
      if (session.checkout_url) {
        window.location.href = session.checkout_url;
        return;
      }
      setError("Stripe did not return a checkout URL. Please try again.");
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Could not restart Stripe Checkout.",
      );
    } finally {
      setRetrying(false);
    }
  };

  return (
    <div className="container max-w-2xl py-20">
      <div className="border border-hairline bg-white p-8 text-center sm:p-12">
        <Ban className="mx-auto mb-4 h-11 w-11 text-obsidian" strokeWidth={1.3} />
        <p className="text-[11px] font-medium uppercase tracking-[0.22em] text-stone">
          Order #{orderNumber}
        </p>
        <h1 className="mt-2 font-display text-4xl font-normal text-obsidian">
          Checkout Cancelled
        </h1>
        <p className="mx-auto mt-3 max-w-md text-sm leading-relaxed text-stone">
          No payment was captured and your order remains awaiting payment. You can resume Stripe
          Checkout whenever you are ready or cancel the order to release stock.
        </p>

        {error ? (
          <div className="mx-auto mt-5 max-w-md border border-destructive/40 bg-alabaster px-4 py-3 text-xs text-destructive">
            {error}
          </div>
        ) : null}

        <div className="mt-8 flex flex-wrap justify-center gap-3">
          <Button size="lg" disabled={retrying} onClick={() => void handleRetry()} className="gap-2">
            <RotateCcw className="h-4 w-4" />
            {retrying ? "Starting Stripe Checkout..." : "Retry Payment with Stripe"}
          </Button>
          <Link href={`/orders/${encodeURIComponent(orderNumber)}${tokenQs}`}>
            <Button variant="outline" size="lg">
              View Order Details
            </Button>
          </Link>
        </div>
      </div>
    </div>
  );
}

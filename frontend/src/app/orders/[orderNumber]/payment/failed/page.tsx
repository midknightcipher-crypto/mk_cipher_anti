"use client";

import { useState } from "react";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { AlertCircle, RotateCcw } from "lucide-react";

import { Button } from "@/components/ui/button";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import type { CreateStripePaymentResponse } from "@/types/order";

export default function PaymentFailedPage() {
  const { orderNumber } = useParams<{ orderNumber: string }>();
  const searchParams = useSearchParams();
  const token = searchParams.get("token");
  const initialReason = searchParams.get("reason");
  const tokenQs = token ? `?token=${encodeURIComponent(token)}` : "";

  const [retrying, setRetrying] = useState(false);
  const [error, setError] = useState<string | null>(initialReason);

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
        err instanceof ApiClientError ? err.message : "Could not retry Stripe payment right now.",
      );
    } finally {
      setRetrying(false);
    }
  };

  return (
    <div className="container max-w-2xl py-20">
      <div className="border border-hairline bg-white p-8 text-center sm:p-12">
        <AlertCircle className="mx-auto mb-4 h-11 w-11 text-destructive" strokeWidth={1.3} />
        <p className="text-[11px] font-medium uppercase tracking-[0.22em] text-stone">
          Order #{orderNumber}
        </p>
        <h1 className="mt-2 font-display text-4xl font-normal text-obsidian">
          Payment Could Not Complete
        </h1>
        <p className="mx-auto mt-3 max-w-md text-sm leading-relaxed text-stone">
          Your order has <strong>not</strong> been marked paid. Your inventory remains reserved so
          you can retry payment or cancel the order cleanly.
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

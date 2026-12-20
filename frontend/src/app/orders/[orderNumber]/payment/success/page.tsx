"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { AlertCircle, CheckCircle2, Clock, RefreshCw } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import type { PaymentVerifyResponse } from "@/types/order";

export default function PaymentSuccessPage() {
  const { orderNumber } = useParams<{ orderNumber: string }>();
  const searchParams = useSearchParams();
  const token = searchParams.get("token");
  const sessionId = searchParams.get("session_id");

  const [state, setState] = useState<PaymentVerifyResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [checking, setChecking] = useState(true);

  const tokenQs = token ? `?token=${encodeURIComponent(token)}` : "";

  const verify = useCallback(async () => {
    setChecking(true);
    setError(null);
    const params = new URLSearchParams();
    if (token) params.set("token", token);
    if (sessionId) params.set("session_id", sessionId);
    const qs = params.toString() ? `?${params.toString()}` : "";

    try {
      const res = await apiFetch<PaymentVerifyResponse>(
        `/payments/orders/${encodeURIComponent(orderNumber)}/verify${qs}`,
      );
      setState(res);
      return res;
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not verify payment status.");
      return null;
    } finally {
      setChecking(false);
    }
  }, [orderNumber, sessionId, token]);

  useEffect(() => {
    let active = true;
    let attempts = 0;

    const run = async () => {
      const res = await verify();
      if (!active) return;
      if (res && res.payment_status === "pending" && attempts < 2) {
        attempts += 1;
        setTimeout(() => {
          if (active) void run();
        }, 2500);
      }
    };

    void run();
    return () => {
      active = false;
    };
  }, [verify]);

  const isPaid = state?.payment_status === "paid";
  const isFailed = state?.payment_status === "failed";

  return (
    <div className="container max-w-2xl py-20">
      <div className="border border-hairline bg-white p-8 text-center sm:p-12">
        {checking && !state ? (
          <RefreshCw className="mx-auto mb-4 h-10 w-10 animate-spin text-obsidian" strokeWidth={1.3} />
        ) : isPaid ? (
          <CheckCircle2 className="mx-auto mb-4 h-11 w-11 text-obsidian" strokeWidth={1.3} />
        ) : isFailed ? (
          <AlertCircle className="mx-auto mb-4 h-11 w-11 text-destructive" strokeWidth={1.3} />
        ) : (
          <Clock className="mx-auto mb-4 h-11 w-11 text-obsidian" strokeWidth={1.3} />
        )}

        <p className="text-[11px] font-medium uppercase tracking-[0.22em] text-stone">
          Order #{orderNumber}
        </p>

        <h1 className="mt-2 font-display text-4xl font-normal text-obsidian">
          {checking && !state
            ? "Verifying Payment..."
            : isPaid
              ? "Payment Verified"
              : isFailed
                ? "Payment Did Not Succeed"
                : "Awaiting Stripe Confirmation"}
        </h1>

        <p className="mx-auto mt-3 max-w-md text-sm leading-relaxed text-stone">
          {error
            ? error
            : state?.message ??
              "Checking authoritative payment confirmation with our backend and Stripe."}
        </p>

        {state ? (
          <div className="mt-6 flex flex-wrap justify-center gap-2">
            <Badge variant="outline">Order: {state.order_status.replace(/_/g, " ")}</Badge>
            <Badge variant={isPaid ? "default" : "outline"}>
              Payment: {state.payment_status.replace(/_/g, " ")}
            </Badge>
          </div>
        ) : null}

        <div className="mt-8 flex flex-wrap justify-center gap-3">
          {!isPaid && !isFailed ? (
            <Button variant="outline" disabled={checking} onClick={() => void verify()}>
              {checking ? "Checking..." : "Check Status Again"}
            </Button>
          ) : null}
          {isFailed ? (
            <Link href={`/orders/${encodeURIComponent(orderNumber)}/payment/failed${tokenQs}`}>
              <Button>Retry Payment</Button>
            </Link>
          ) : null}
          <Link href={`/orders/${encodeURIComponent(orderNumber)}${tokenQs}`}>
            <Button variant={isPaid ? "default" : "outline"}>View Order Details</Button>
          </Link>
        </div>
      </div>
    </div>
  );
}

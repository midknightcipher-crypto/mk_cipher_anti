"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";

import { Button } from "@/components/ui/button";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import type { AuthMessageResponse } from "@/types/auth";

function VerifyEmailInner() {
  const searchParams = useSearchParams();
  const token = searchParams.get("token");
  const [status, setStatus] = useState<"loading" | "success" | "error">("loading");
  const [message, setMessage] = useState("Verifying your email address...");

  useEffect(() => {
    if (!token) {
      setStatus("error");
      setMessage("Verification token is missing from this link.");
      return;
    }

    let cancelled = false;
    apiFetch<AuthMessageResponse>("/auth/verify-email", {
      method: "POST",
      skipAuthRefresh: true,
      body: JSON.stringify({ token }),
    })
      .then((res) => {
        if (!cancelled) {
          setStatus("success");
          setMessage(res.message);
        }
      })
      .catch((error) => {
        if (!cancelled) {
          setStatus("error");
          setMessage(
            error instanceof ApiClientError
              ? error.message
              : "Verification failed. Please request a new link.",
          );
        }
      });

    return () => {
      cancelled = true;
    };
  }, [token]);

  return (
    <div className="container flex min-h-[70vh] items-center justify-center py-16">
      <div className="w-full max-w-md border border-hairline bg-white p-8 text-center md:p-10">
        <p className="text-[11px] font-medium uppercase tracking-nav text-stone">
          Email Verification
        </p>
        <h1 className="mt-2 font-display text-4xl font-normal text-obsidian">
          {status === "loading"
            ? "Verifying..."
            : status === "success"
              ? "Verified"
              : "Link Invalid"}
        </h1>
        <p className="mt-4 text-sm leading-relaxed text-stone">{message}</p>
        <div className="mt-8 flex justify-center gap-3">
          <Link href="/account">
            <Button>Go to Account</Button>
          </Link>
          <Link href="/login">
            <Button variant="outline">Sign In</Button>
          </Link>
        </div>
      </div>
    </div>
  );
}

export default function VerifyEmailPage() {
  return (
    <Suspense
      fallback={
        <div className="container flex min-h-[70vh] items-center justify-center py-16">
          <div className="h-64 w-full max-w-md animate-pulse border border-hairline bg-white" />
        </div>
      }
    >
      <VerifyEmailInner />
    </Suspense>
  );
}

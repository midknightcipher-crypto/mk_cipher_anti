"use client";

import { useEffect } from "react";
import Link from "next/link";

import { Button } from "@/components/ui/button";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error("Unhandled storefront error:", error);
  }, [error]);

  return (
    <div className="container flex min-h-[65vh] flex-col items-center justify-center py-20 text-center">
      <p className="text-[11px] font-medium uppercase tracking-[0.26em] text-stone">
        Unexpected Error
      </p>
      <h1 className="mt-3 font-display text-4xl font-normal text-obsidian sm:text-5xl">
        Something went wrong
      </h1>
      <p className="mt-4 max-w-md text-sm leading-relaxed text-stone">
        We encountered an issue while rendering this page. Please try again or return to the
        storefront.
      </p>
      <div className="mt-8 flex flex-wrap justify-center gap-3">
        <Button size="lg" onClick={reset}>
          Try Again
        </Button>
        <Link href="/">
          <Button variant="outline" size="lg">
            Return Home
          </Button>
        </Link>
      </div>
    </div>
  );
}

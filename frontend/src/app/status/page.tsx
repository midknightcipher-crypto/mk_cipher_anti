import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";

import { HealthStatusCard } from "@/components/status/health-status-card";
import { SITE_CONFIG } from "@/lib/constants";

export const metadata: Metadata = {
  title: "System Status",
  description: `Live backend API and PostgreSQL connectivity status for ${SITE_CONFIG.name}.`,
};

export default function StatusPage() {
  return (
    <div className="container py-16 lg:py-24">
      <div className="mb-10 space-y-4">
        <Link
          href="/"
          className="inline-flex items-center text-[11px] font-medium uppercase tracking-nav text-stone transition-colors hover:text-obsidian"
        >
          <ArrowLeft className="mr-2 h-3.5 w-3.5" />
          Back to Storefront
        </Link>
        <h1 className="font-display text-4xl font-normal text-obsidian sm:text-5xl">
          System Status
        </h1>
        <p className="max-w-2xl text-sm leading-relaxed text-stone">
          Real-time diagnostic check querying{" "}
          <code className="border border-hairline bg-white px-1.5 py-0.5 text-xs text-obsidian">
            {SITE_CONFIG.apiBaseUrl}/health
          </code>
          . No mock responses are returned on failure.
        </p>
      </div>

      <HealthStatusCard />
    </div>
  );
}

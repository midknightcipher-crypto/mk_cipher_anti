import Link from "next/link";
import { ArrowRight } from "lucide-react";

import { ProductCard } from "@/components/catalog/product-card";
import type { HomepageSection } from "@/types/storefront";

interface ProductSectionProps {
  section: HomepageSection;
  background?: "white" | "alabaster";
  emptyTitle?: string;
  emptyDescription?: string;
  emptyCtaLabel?: string;
  emptyCtaHref?: string;
}

export function ProductSection({
  section,
  background = "alabaster",
  emptyTitle = "No products available yet",
  emptyDescription = "Active in-stock pieces will appear here automatically as soon as they are published.",
  emptyCtaLabel,
  emptyCtaHref,
}: ProductSectionProps) {
  const bgClass = background === "white" ? "bg-white" : "bg-alabaster";

  return (
    <section className={`border-b border-hairline ${bgClass} py-16 lg:py-24`}>
      <div className="container">
        <div className="mb-10 flex flex-col justify-between gap-4 border-b border-hairline pb-5 sm:flex-row sm:items-end">
          <div className="space-y-1.5">
            {section.title ? (
              <h2 className="font-display text-3xl font-normal text-obsidian sm:text-4xl">
                {section.title}
              </h2>
            ) : null}
            {section.subtitle ? (
              <p className="text-sm text-stone">{section.subtitle}</p>
            ) : null}
          </div>

          {section.cta_label && section.cta_url ? (
            <Link
              href={section.cta_url}
              className="inline-flex shrink-0 items-center gap-1.5 text-[11px] font-medium uppercase tracking-nav text-obsidian underline underline-offset-4 transition-opacity hover:opacity-65"
            >
              {section.cta_label}
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          ) : null}
        </div>

        {section.products.length === 0 ? (
          <div className="border border-hairline bg-white/60 px-6 py-14 text-center">
            <p className="font-display text-2xl text-obsidian">{emptyTitle}</p>
            <p className="mx-auto mt-2 max-w-md text-sm text-stone">{emptyDescription}</p>
            {emptyCtaLabel && emptyCtaHref ? (
              <Link
                href={emptyCtaHref}
                className="mt-5 inline-flex items-center gap-1.5 border border-obsidian px-6 py-2.5 text-[11px] font-medium uppercase tracking-nav text-obsidian transition-colors hover:bg-obsidian hover:text-white"
              >
                {emptyCtaLabel}
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            ) : null}
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-x-4 gap-y-10 sm:gap-x-6 lg:grid-cols-4">
            {section.products.map((product) => (
              <ProductCard key={product.id} product={product} />
            ))}
          </div>
        )}
      </div>
    </section>
  );
}

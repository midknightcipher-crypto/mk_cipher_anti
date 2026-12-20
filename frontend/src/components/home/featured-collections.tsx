import Image from "next/image";
import Link from "next/link";
import { ArrowRight } from "lucide-react";

import type { HomepageSection } from "@/types/storefront";

export function FeaturedCollectionsSection({ section }: { section: HomepageSection }) {
  return (
    <section className="border-b border-hairline bg-alabaster py-16 lg:py-24">
      <div className="container">
        <div className="mb-10 flex flex-col justify-between gap-4 border-b border-hairline pb-5 sm:flex-row sm:items-end">
          <div className="space-y-1.5">
            <h2 className="font-display text-3xl font-normal text-obsidian sm:text-4xl">
              {section.title ?? "Featured Collections"}
            </h2>
            {section.subtitle ? (
              <p className="text-sm text-stone">{section.subtitle}</p>
            ) : null}
          </div>
          {section.cta_label && section.cta_url ? (
            <Link
              href={section.cta_url}
              className="inline-flex shrink-0 items-center gap-1.5 text-[11px] font-medium uppercase tracking-nav text-obsidian underline underline-offset-4 hover:opacity-65"
            >
              {section.cta_label}
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          ) : null}
        </div>

        {section.collections.length === 0 ? (
          <div className="border border-hairline bg-white px-6 py-12 text-center text-sm text-stone">
            Seasonal collections will appear here once published.
          </div>
        ) : (
          <div className="grid gap-6 md:grid-cols-2">
            {section.collections.map((col) => (
              <Link
                key={col.id}
                href={`/collections/${col.slug}`}
                className="group relative flex min-h-[420px] items-end overflow-hidden bg-obsidian p-8 text-white sm:p-10"
              >
                {col.banner_url ? (
                  <Image
                    src={col.banner_url}
                    alt={col.name}
                    fill
                    sizes="(max-width: 768px) 100vw, 50vw"
                    className="object-cover opacity-80 transition-transform duration-700 ease-out group-hover:scale-[1.04]"
                  />
                ) : null}
                <div
                  className="absolute inset-0 bg-gradient-to-t from-obsidian/85 via-obsidian/35 to-transparent"
                  aria-hidden="true"
                />
                <div className="relative max-w-md space-y-3">
                  <p className="text-[11px] uppercase tracking-[0.2em] text-neutral-300">
                    Collection &middot; {col.product_count} Pieces
                  </p>
                  <h3 className="font-display text-3xl font-normal sm:text-4xl">{col.name}</h3>
                  {col.description ? (
                    <p className="text-sm leading-relaxed text-neutral-200">{col.description}</p>
                  ) : null}
                  <span className="inline-flex items-center gap-2 pt-2 text-[11px] font-medium uppercase tracking-nav text-white underline underline-offset-4">
                    Explore Collection
                    <ArrowRight className="h-3.5 w-3.5" />
                  </span>
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}

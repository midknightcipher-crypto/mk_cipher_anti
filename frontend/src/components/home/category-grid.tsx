import Image from "next/image";
import Link from "next/link";
import { ArrowUpRight } from "lucide-react";

import type { HomepageSection } from "@/types/storefront";

export function CategoryGridSection({ section }: { section: HomepageSection }) {
  return (
    <section className="border-b border-hairline bg-white py-16 lg:py-24">
      <div className="container">
        <div className="mb-10 flex flex-col justify-between gap-3 border-b border-hairline pb-5 sm:flex-row sm:items-end">
          <div className="space-y-1.5">
            <h2 className="font-display text-3xl font-normal text-obsidian sm:text-4xl">
              {section.title ?? "Shop by Category"}
            </h2>
            {section.subtitle ? (
              <p className="text-sm text-stone">{section.subtitle}</p>
            ) : null}
          </div>
        </div>

        {section.categories.length === 0 ? (
          <div className="border border-hairline bg-alabaster px-6 py-12 text-center text-sm text-stone">
            Categories are being curated. Please check back shortly.
          </div>
        ) : (
          <div className="grid gap-6 md:grid-cols-3">
            {section.categories.map((cat) => (
              <Link
                key={cat.id}
                href={`/categories/${cat.slug}`}
                className="group relative block aspect-[3/4] overflow-hidden bg-[#EFEFEB]"
              >
                {cat.image_url ? (
                  <Image
                    src={cat.image_url}
                    alt={cat.name}
                    fill
                    sizes="(max-width: 768px) 100vw, 33vw"
                    className="object-cover transition-transform duration-700 ease-out group-hover:scale-[1.04]"
                  />
                ) : null}
                <div
                  className="absolute inset-0 bg-gradient-to-t from-obsidian/70 via-obsidian/15 to-transparent transition-opacity duration-500 group-hover:from-obsidian/80"
                  aria-hidden="true"
                />
                <div className="absolute inset-x-0 bottom-0 flex items-end justify-between p-6 text-white sm:p-8">
                  <div>
                    <p className="font-display text-3xl font-normal">{cat.name}</p>
                    <p className="mt-1 text-[11px] uppercase tracking-nav text-neutral-300">
                      {cat.product_count} {cat.product_count === 1 ? "Piece" : "Pieces"}
                    </p>
                  </div>
                  <span className="inline-flex h-10 w-10 items-center justify-center border border-white/60 transition-colors group-hover:bg-white group-hover:text-obsidian">
                    <ArrowUpRight className="h-4 w-4" />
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

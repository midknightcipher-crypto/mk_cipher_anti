import Image from "next/image";
import Link from "next/link";
import { ArrowLeft, ArrowRight, RotateCcw } from "lucide-react";

import { fetchCategoriesTreeServer } from "@/lib/storefront-api";

export const dynamic = "force-dynamic";

export const metadata = {
  title: "Categories",
  description: "Explore all menswear categories and subcategories.",
};

interface CategoriesIndexPageProps {
  searchParams: Promise<{ from?: string; q?: string }>;
}

export default async function CategoriesIndexPage({ searchParams }: CategoriesIndexPageProps) {
  const [categories, sp] = await Promise.all([
    fetchCategoriesTreeServer(),
    searchParams,
  ]);
  const cameFromSearch = sp.from === "search";
  const lastQuery = (sp.q ?? "").trim();
  const backToSearchHref = lastQuery ? `/search?q=${encodeURIComponent(lastQuery)}` : "/search";

  return (
    <div className="container py-12 lg:py-16">
      {cameFromSearch ? (
        <div className="mb-8 flex flex-col justify-between gap-3 border border-hairline bg-white px-5 py-4 sm:flex-row sm:items-center">
          <p className="text-xs text-charcoal">
            {lastQuery ? (
              <>
                No matches for <span className="font-medium text-obsidian">“{lastQuery}”</span>?
                Browse by category below or adjust your search.
              </>
            ) : (
              "Explore by category below or return to search with fresh filters."
            )}
          </p>
          <div className="flex flex-wrap items-center gap-4">
            <Link
              href={backToSearchHref}
              className="inline-flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-nav text-obsidian underline underline-offset-4 hover:opacity-65"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to Search
            </Link>
            <Link
              href="/search"
              className="inline-flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-nav text-stone hover:text-obsidian"
            >
              <RotateCcw className="h-3 w-3" />
              Reset Filters
            </Link>
          </div>
        </div>
      ) : null}

      <div className="mb-12 border-b border-hairline pb-8">
        <p className="text-[11px] font-medium uppercase tracking-nav text-stone">
          Directory
        </p>
        <h1 className="mt-2 font-display text-4xl font-normal text-obsidian sm:text-5xl">
          Shop by Category
        </h1>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-stone">
          Browse our complete architecture of menswear silhouettes across T-shirts, shirts, and
          jeans — dynamically organized from our catalog.
        </p>
      </div>

      {categories.length === 0 ? (
        <div className="border border-hairline bg-white px-6 py-20 text-center text-sm text-stone">
          No active categories are available right now.
        </div>
      ) : (
        <div className="space-y-16">
          {categories.map((cat) => (
            <section key={cat.id} className="border-b border-hairline pb-14 last:border-b-0">
              <div className="grid items-center gap-8 lg:grid-cols-12">
                <Link
                  href={`/categories/${cat.slug}`}
                  className="group relative block aspect-[4/3] overflow-hidden bg-[#EFEFEB] lg:col-span-5"
                >
                  {cat.image_url ? (
                    <Image
                      src={cat.image_url}
                      alt={cat.name}
                      fill
                      sizes="(max-width: 1024px) 100vw, 42vw"
                      className="object-cover transition-transform duration-700 ease-out group-hover:scale-[1.03]"
                    />
                  ) : null}
                  <div
                    className="absolute inset-0 bg-gradient-to-t from-obsidian/70 via-obsidian/15 to-transparent"
                    aria-hidden="true"
                  />
                  <div className="absolute inset-x-0 bottom-0 p-6 text-white">
                    <h2 className="font-display text-3xl font-normal sm:text-4xl">{cat.name}</h2>
                    <p className="mt-1 text-[11px] uppercase tracking-nav text-neutral-300">
                      {cat.product_count} {cat.product_count === 1 ? "Product" : "Products"}
                    </p>
                  </div>
                </Link>

                <div className="space-y-6 lg:col-span-7 lg:pl-4">
                  <div className="flex flex-wrap items-baseline justify-between gap-3">
                    <div>
                      <h3 className="font-display text-2xl text-obsidian">{cat.name}</h3>
                      {cat.description ? (
                        <p className="mt-1 max-w-xl text-sm text-stone">{cat.description}</p>
                      ) : null}
                    </div>
                    <Link
                      href={`/categories/${cat.slug}`}
                      className="inline-flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-nav text-obsidian underline underline-offset-4 hover:opacity-65"
                    >
                      View All {cat.name}
                      <ArrowRight className="h-3.5 w-3.5" />
                    </Link>
                  </div>

                  {cat.subcategories.length > 0 ? (
                    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                      <Link
                        href={`/categories/${cat.slug}`}
                        className="flex items-center justify-center border border-obsidian bg-obsidian px-4 py-3 text-xs font-medium uppercase tracking-nav text-white transition-opacity hover:opacity-85"
                      >
                        <span>All</span>
                      </Link>
                      {cat.subcategories.map((sub) => (
                        <Link
                          key={sub.id}
                          href={`/categories/${cat.slug}?subcategory=${encodeURIComponent(sub.slug)}`}
                          className="flex items-center justify-center border border-hairline bg-white px-4 py-3 text-xs font-medium text-obsidian transition-colors hover:border-obsidian"
                        >
                          <span className="truncate">{sub.name}</span>
                        </Link>
                      ))}
                    </div>
                  ) : null}
                </div>
              </div>
            </section>
          ))}
        </div>
      )}
    </div>
  );
}

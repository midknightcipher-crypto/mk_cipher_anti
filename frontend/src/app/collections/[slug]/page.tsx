import { Suspense } from "react";
import { notFound } from "next/navigation";

import { CatalogListingView } from "@/components/catalog/catalog-listing-view";
import { fetchProductsServer } from "@/lib/storefront-api";

export const dynamic = "force-dynamic";

interface CollectionPageProps {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{ sort?: string; sort_by?: string; page?: string }>;
}

export default async function CollectionPage({ params, searchParams }: CollectionPageProps) {
  const { slug } = await params;
  const sp = await searchParams;
  const sort = sp.sort_by ?? sp.sort ?? (slug === "best-sellers" ? "best_selling" : "newest");
  const page = Math.max(1, Number(sp.page ?? "1") || 1);

  const { data } = await fetchProductsServer({
    collection: slug,
    sortBy: sort,
    page,
    limit: 12,
  });

  if (!data || !data.collection) {
    notFound();
  }

  return (
    <Suspense
      fallback={<div className="container py-20 text-sm text-stone">Loading collection...</div>}
    >
      <CatalogListingView
        title={data.collection.name}
        description={data.collection.description}
        data={data}
        basePath={`/collections/${slug}`}
        currentSort={sort}
      />
    </Suspense>
  );
}

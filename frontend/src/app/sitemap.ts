import type { MetadataRoute } from "next";

import { SITE_CONFIG } from "@/lib/constants";

interface SitemapSlug {
  slug: string;
  updated_at: string;
}

interface SitemapPayload {
  products: SitemapSlug[];
  categories: SitemapSlug[];
  collections: SitemapSlug[];
}

export const dynamic = "force-dynamic";

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const base = SITE_CONFIG.siteUrl.replace(/\/$/, "");
  const now = new Date();

  const staticRoutes: MetadataRoute.Sitemap = [
    "",
    "/about",
    "/contact",
    "/faq",
    "/size-guide",
    "/track-order",
    "/categories",
    "/search",
    "/policies/shipping",
    "/policies/returns",
    "/policies/privacy",
    "/policies/terms",
    "/policies/cancellation",
  ].map((path) => ({
    url: `${base}${path}`,
    lastModified: now,
    changeFrequency: path === "" ? "daily" : "weekly",
    priority: path === "" ? 1.0 : 0.7,
  }));

  try {
    const res = await fetch(`${SITE_CONFIG.apiBaseUrl}/seo/sitemap`, { cache: "no-store" });
    if (!res.ok) return staticRoutes;
    const data = (await res.json()) as SitemapPayload;

    const dynamicRoutes: MetadataRoute.Sitemap = [
      ...data.categories.map((c) => ({
        url: `${base}/categories/${encodeURIComponent(c.slug)}`,
        lastModified: new Date(c.updated_at),
        changeFrequency: "weekly" as const,
        priority: 0.85,
      })),
      ...data.collections.map((c) => ({
        url: `${base}/collections/${encodeURIComponent(c.slug)}`,
        lastModified: new Date(c.updated_at),
        changeFrequency: "weekly" as const,
        priority: 0.8,
      })),
      ...data.products.map((p) => ({
        url: `${base}/products/${encodeURIComponent(p.slug)}`,
        lastModified: new Date(p.updated_at),
        changeFrequency: "daily" as const,
        priority: 0.9,
      })),
    ];

    return [...staticRoutes, ...dynamicRoutes];
  } catch {
    return staticRoutes;
  }
}

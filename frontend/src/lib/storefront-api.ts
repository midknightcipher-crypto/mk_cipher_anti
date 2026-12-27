import { cookies } from "next/headers";

import { SITE_CONFIG } from "@/lib/constants";
import type {
  CategoryDetail,
  CategoryTree,
  HomepageResponse,
  ProductDetail,
  ProductListResponse,
  StorefrontChrome,
} from "@/types/storefront";

async function buildForwardCookieHeader(): Promise<Record<string, string>> {
  try {
    const store = await cookies();
    const header = store.toString();
    return header ? { Cookie: header } : {};
  } catch {
    return {};
  }
}

export async function fetchStorefrontChromeServer(): Promise<StorefrontChrome | null> {
  try {
    const res = await fetch(`${SITE_CONFIG.apiBaseUrl}/storefront/chrome`, {
      headers: { Accept: "application/json" },
      cache: "no-store",
    });
    if (!res.ok) return null;
    return (await res.json()) as StorefrontChrome;
  } catch {
    return null;
  }
}

export async function fetchHomepageServer(): Promise<{
  data: HomepageResponse | null;
  error: string | null;
}> {
  try {
    const cookieHeader = await buildForwardCookieHeader();
    const res = await fetch(`${SITE_CONFIG.apiBaseUrl}/storefront/homepage`, {
      headers: { Accept: "application/json", ...cookieHeader },
      cache: "no-store",
    });
    if (!res.ok) {
      return { data: null, error: "Unable to load homepage content right now." };
    }
    return { data: (await res.json()) as HomepageResponse, error: null };
  } catch {
    return {
      data: null,
      error: "Unable to reach the store API right now. Please try again in a moment.",
    };
  }
}

export async function fetchCategoriesTreeServer(): Promise<CategoryTree[]> {
  try {
    const res = await fetch(`${SITE_CONFIG.apiBaseUrl}/categories`, {
      headers: { Accept: "application/json" },
      cache: "no-store",
    });
    if (!res.ok) return [];
    return (await res.json()) as CategoryTree[];
  } catch {
    return [];
  }
}

export interface ServerFetchResult<T> {
  data: T | null;
  notFound: boolean;
  error: string | null;
}

export async function fetchCategoryDetailResult(
  slug: string,
): Promise<ServerFetchResult<CategoryDetail>> {
  try {
    const res = await fetch(`${SITE_CONFIG.apiBaseUrl}/categories/${encodeURIComponent(slug)}`, {
      headers: { Accept: "application/json" },
      cache: "no-store",
    });
    if (res.status === 404) {
      return { data: null, notFound: true, error: null };
    }
    if (!res.ok) {
      return {
        data: null,
        notFound: false,
        error: `Catalog service returned HTTP ${res.status}. Please try again shortly.`,
      };
    }
    return { data: (await res.json()) as CategoryDetail, notFound: false, error: null };
  } catch {
    return {
      data: null,
      notFound: false,
      error: "Unable to connect to the catalog service. Please try again shortly.",
    };
  }
}

export async function fetchCategoryDetailServer(slug: string): Promise<CategoryDetail | null> {
  const result = await fetchCategoryDetailResult(slug);
  return result.data;
}

export async function fetchProductsServer(params: {
  category?: string;
  subcategory?: string;
  collection?: string;
  q?: string;
  size?: string;
  color?: string;
  productType?: string;
  fit?: string;
  pattern?: string;
  availability?: string;
  minPrice?: string | number;
  maxPrice?: string | number;
  sortBy?: string;
  sort?: string;
  page?: number;
  limit?: number;
  pageSize?: number;
}): Promise<{ data: ProductListResponse | null; error: string | null }> {
  const qs = new URLSearchParams();
  if (params.category) qs.set("category", params.category);
  if (params.subcategory) qs.set("subcategory", params.subcategory);
  if (params.collection) qs.set("collection", params.collection);
  if (params.q) qs.set("q", params.q);
  if (params.size) qs.set("size", params.size);
  if (params.color) qs.set("color", params.color);
  if (params.productType) qs.set("product_type", params.productType);
  if (params.fit) qs.set("fit", params.fit);
  if (params.pattern) qs.set("pattern", params.pattern);
  if (params.availability) qs.set("availability", params.availability);
  if (params.minPrice !== undefined && params.minPrice !== "") {
    qs.set("min_price", String(params.minPrice));
  }
  if (params.maxPrice !== undefined && params.maxPrice !== "") {
    qs.set("max_price", String(params.maxPrice));
  }
  if (params.sortBy ?? params.sort) qs.set("sort_by", String(params.sortBy ?? params.sort));
  if (params.page) qs.set("page", String(params.page));
  if (params.limit ?? params.pageSize) qs.set("limit", String(params.limit ?? params.pageSize));

  try {
    const res = await fetch(`${SITE_CONFIG.apiBaseUrl}/products?${qs.toString()}`, {
      headers: { Accept: "application/json" },
      cache: "no-store",
    });
    if (!res.ok) {
      let msg = "Unable to load products for this selection.";
      try {
        const body = (await res.json()) as { error?: { message?: string } };
        if (body?.error?.message) msg = body.error.message;
      } catch {
        // ignore parse failure
      }
      return { data: null, error: msg };
    }
    return { data: (await res.json()) as ProductListResponse, error: null };
  } catch {
    return {
      data: null,
      error: "Unable to connect to the catalog service. Please try again shortly.",
    };
  }
}

export async function fetchProductDetailResult(
  slug: string,
): Promise<ServerFetchResult<ProductDetail>> {
  try {
    const res = await fetch(`${SITE_CONFIG.apiBaseUrl}/products/${encodeURIComponent(slug)}`, {
      headers: { Accept: "application/json" },
      cache: "no-store",
    });
    if (res.status === 404) {
      return { data: null, notFound: true, error: null };
    }
    if (!res.ok) {
      return {
        data: null,
        notFound: false,
        error: `Product service returned HTTP ${res.status}. Please try again shortly.`,
      };
    }
    return { data: (await res.json()) as ProductDetail, notFound: false, error: null };
  } catch {
    return {
      data: null,
      notFound: false,
      error: "Unable to connect to the product service. Please try again shortly.",
    };
  }
}

export async function fetchProductDetailServer(slug: string): Promise<ProductDetail | null> {
  const result = await fetchProductDetailResult(slug);
  return result.data;
}

const rawApiUrl = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1").trim();

export const SITE_CONFIG = {
  name: "MIDKNIGHT CIPHER",
  tagline: "Modern menswear engineered in monochrome.",
  apiBaseUrl: rawApiUrl.replace(/\/+$/, ""),
  siteUrl: (process.env.NEXT_PUBLIC_SITE_URL ?? "http://localhost:3000").trim().replace(/\/+$/, ""),
  defaultCurrency: process.env.NEXT_PUBLIC_DEFAULT_CURRENCY ?? "INR",
} as const;

export const PRIMARY_NAV = [
  { label: "New Arrivals", href: "/collections/new-arrivals" },
  { label: "T-Shirts", href: "/categories/t-shirts" },
  { label: "Shirts", href: "/categories/shirts" },
  { label: "Jeans", href: "/categories/jeans" },
] as const;

import Link from "next/link";

import { SITE_CONFIG } from "@/lib/constants";
import type { FooterConfig } from "@/types/storefront";

interface SiteFooterProps {
  footer: FooterConfig | null;
}

const FALLBACK_COLUMNS = [
  {
    heading: "Shop",
    links: [
      { label: "New Arrivals", href: "/collections/new-arrivals" },
      { label: "T-Shirts", href: "/categories/t-shirts" },
      { label: "Shirts", href: "/categories/shirts" },
      { label: "Jeans", href: "/categories/jeans" },
    ],
  },
  {
    heading: "Company",
    links: [
      { label: "About Us", href: "/about" },
      { label: "Contact", href: "/contact" },
      { label: "FAQ", href: "/faq" },
      { label: "Size Guide", href: "/size-guide" },
      { label: "Track Order", href: "/track-order" },
      { label: "Search Catalog", href: "/search" },
    ],
  },
  {
    heading: "Customer Support",
    links: [
      { label: "Shipping Policy", href: "/policies/shipping" },
      { label: "Returns & Exchanges", href: "/policies/returns" },
      { label: "Cancellation Policy", href: "/policies/cancellation" },
      { label: "Privacy Policy", href: "/policies/privacy" },
      { label: "Terms of Service", href: "/policies/terms" },
    ],
  },
];

export function SiteFooter({ footer }: SiteFooterProps) {
  const year = new Date().getFullYear();
  const brandName = footer?.brand_name ?? SITE_CONFIG.name;
  const description =
    footer?.description ??
    "Contemporary menswear crafted in disciplined silhouettes, heavyweight natural fabrics, and timeless monochrome tones.";
  const columns = footer?.columns ?? FALLBACK_COLUMNS;
  const socials = footer?.socials ?? [
    { platform: "Instagram", url: "https://instagram.com/midknightcipher" },
    { platform: "X", url: "https://x.com/midknightcipher" },
    { platform: "Pinterest", url: "https://pinterest.com/midknightcipher" },
  ];
  const supportEmail = footer?.support_email ?? "support@midknightcipher.com";
  const supportHours = footer?.support_hours ?? "Mon–Sat, 10:00–18:00 IST";
  const currency = footer?.default_currency ?? SITE_CONFIG.defaultCurrency;

  return (
    <footer className="border-t border-hairline bg-obsidian text-white">
      <div className="container py-16 lg:py-20">
        <div className="grid gap-12 lg:grid-cols-12">
          <div className="space-y-5 lg:col-span-4">
            <Link
              href="/"
              className="inline-block font-display text-2xl uppercase tracking-brand text-white"
            >
              {brandName}
            </Link>
            <p className="max-w-sm text-sm leading-relaxed text-neutral-400">{description}</p>
            <div className="space-y-1 pt-2 text-xs text-neutral-400">
              <p>
                Support:{" "}
                <a
                  href={`mailto:${supportEmail}`}
                  className="text-neutral-200 underline underline-offset-4 hover:text-white"
                >
                  {supportEmail}
                </a>
              </p>
              <p>{supportHours}</p>
            </div>
            <div className="flex flex-wrap gap-5 pt-2">
              {socials.map((s) => (
                <a
                  key={s.platform}
                  href={s.url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-[11px] font-medium uppercase tracking-nav text-neutral-400 transition-colors hover:text-white"
                >
                  {s.platform}
                </a>
              ))}
            </div>
          </div>

          <div className="grid gap-10 sm:grid-cols-3 lg:col-span-8">
            {columns.map((col) => (
              <div key={col.heading} className="space-y-4">
                <p className="text-[11px] font-medium uppercase tracking-nav text-neutral-400">
                  {col.heading}
                </p>
                <ul className="space-y-2.5 text-sm text-neutral-300">
                  {col.links.map((link) => (
                    <li key={link.href}>
                      <Link
                        href={link.href}
                        className="transition-colors hover:text-white"
                      >
                        {link.label}
                      </Link>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>

        <div className="mt-16 flex flex-col items-start justify-between gap-4 border-t border-neutral-800 pt-8 text-xs text-neutral-400 sm:flex-row sm:items-center">
          <p>
            &copy; {year} {brandName}. All rights reserved.
          </p>
          <div className="flex items-center gap-6 uppercase tracking-[0.14em]">
            <Link href="/status" className="hover:text-white">
              System Status
            </Link>
            <span>Currency: {currency}</span>
          </div>
        </div>
      </div>
    </footer>
  );
}

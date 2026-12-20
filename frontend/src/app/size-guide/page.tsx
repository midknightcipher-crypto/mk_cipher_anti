import type { Metadata } from "next";
import Link from "next/link";

import { Button } from "@/components/ui/button";
import { SITE_CONFIG } from "@/lib/constants";

export const dynamic = "force-dynamic";

interface SizeGuideCategory {
  name: string;
  headers: string[];
  rows: Array<{ size: string; col1: string; col2: string; col3: string }>;
}

interface SizeGuideData {
  title?: string;
  note?: string;
  categories?: SizeGuideCategory[];
}

export const metadata: Metadata = {
  title: "Size Guide",
  description: "Garment measurements in inches for MIDKNIGHT CIPHER T-shirts, shirts, and jeans.",
  alternates: { canonical: "/size-guide" },
  openGraph: {
    title: `Size Guide | ${SITE_CONFIG.name}`,
    description: "Find your ideal fit across T-shirts, shirts, and jeans.",
    url: `${SITE_CONFIG.siteUrl}/size-guide`,
  },
};

async function fetchSizeGuide(): Promise<SizeGuideData> {
  try {
    const res = await fetch(`${SITE_CONFIG.apiBaseUrl}/content/pages/page.size_guide`, {
      cache: "no-store",
    });
    if (!res.ok) return {};
    const body = (await res.json()) as { data?: SizeGuideData };
    return body.data ?? {};
  } catch {
    return {};
  }
}

export default async function SizeGuidePage() {
  const guide = await fetchSizeGuide();
  const categories = guide.categories ?? [];

  return (
    <div className="container max-w-4xl py-16 lg:py-24">
      <div className="mb-10 border-b border-hairline pb-6">
        <p className="text-[11px] font-medium uppercase tracking-[0.22em] text-stone">
          Fit Reference
        </p>
        <h1 className="mt-2 font-display text-4xl font-normal text-obsidian sm:text-5xl">
          {guide.title || "Size Guide"}
        </h1>
        <p className="mt-3 text-sm text-stone">
          {guide.note ||
            "All garment measurements are listed in inches and may vary slightly by silhouette."}
        </p>
      </div>

      <div className="space-y-10">
        {categories.map((cat) => (
          <section key={cat.name} className="space-y-3">
            <h2 className="text-xs font-medium uppercase tracking-nav text-obsidian">{cat.name}</h2>
            <div className="overflow-x-auto border border-hairline bg-white">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-hairline bg-alabaster text-[10px] uppercase tracking-nav text-stone">
                  <tr>
                    {cat.headers.map((h) => (
                      <th key={h} className="px-4 py-3">
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-hairline">
                  {cat.rows.map((r) => (
                    <tr key={r.size}>
                      <td className="px-4 py-3 font-medium text-obsidian">{r.size}</td>
                      <td className="px-4 py-3 text-stone">{r.col1}</td>
                      <td className="px-4 py-3 text-stone">{r.col2}</td>
                      <td className="px-4 py-3 text-stone">{r.col3}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        ))}
      </div>

      <div className="mt-12 flex flex-wrap gap-3 border-t border-hairline pt-6">
        <Link href="/categories/t-shirts">
          <Button variant="outline">Shop T-Shirts</Button>
        </Link>
        <Link href="/categories/shirts">
          <Button variant="outline">Shop Shirts</Button>
        </Link>
        <Link href="/categories/jeans">
          <Button variant="outline">Shop Jeans</Button>
        </Link>
      </div>
    </div>
  );
}

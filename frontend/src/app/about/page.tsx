import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";

import { Button } from "@/components/ui/button";
import { SITE_CONFIG } from "@/lib/constants";

export const dynamic = "force-dynamic";

interface AboutContent {
  eyebrow?: string;
  headline?: string;
  lead?: string;
  body?: string;
  seo_title?: string;
  seo_description?: string;
}

async function fetchAbout(): Promise<AboutContent> {
  try {
    const res = await fetch(`${SITE_CONFIG.apiBaseUrl}/content/pages/page.about`, {
      cache: "no-store",
    });
    if (!res.ok) return {};
    const body = (await res.json()) as { data?: AboutContent };
    return body.data ?? {};
  } catch {
    return {};
  }
}

export async function generateMetadata(): Promise<Metadata> {
  const data = await fetchAbout();
  return {
    title: data.seo_title || "About Us",
    description:
      data.seo_description ||
      "Quiet architecture for the modern wardrobe — discover MIDKNIGHT CIPHER.",
    alternates: { canonical: "/about" },
    openGraph: {
      title: `${data.seo_title || "About Us"} | ${SITE_CONFIG.name}`,
      description: data.seo_description || SITE_CONFIG.tagline,
      url: `${SITE_CONFIG.siteUrl}/about`,
      images: ["/images/brand-story.jpg"],
    },
  };
}

export default async function AboutPage() {
  const content = await fetchAbout();
  return (
    <div>
      <section className="border-b border-hairline bg-white">
        <div className="container grid items-center gap-12 py-16 lg:grid-cols-12 lg:py-24">
          <div className="space-y-6 lg:col-span-6">
            <p className="text-[11px] font-medium uppercase tracking-[0.22em] text-stone">
              {content.eyebrow || "About MIDKNIGHT CIPHER"}
            </p>
            <h1 className="font-display text-5xl font-normal leading-tight text-obsidian sm:text-6xl">
              {content.headline || "Quiet architecture for the modern wardrobe."}
            </h1>
            <p className="text-base leading-relaxed text-stone">
              {content.lead ||
                "MIDKNIGHT CIPHER was built around a singular belief: contemporary menswear does not need loud graphics or fleeting trends to command presence."}
            </p>
            <p className="text-sm leading-relaxed text-stone">
              {content.body ||
                "Our foundational capsule concentrates on three pillars — T-shirts, shirts, and jeans — developed with obsessive attention to collar recovery, shoulder drop, drape, and wash longevity."}
            </p>
            <div className="flex flex-wrap gap-3 pt-2">
              <Link href="/collections/all">
                <Button size="lg">Explore All Essentials</Button>
              </Link>
              <Link href="/contact">
                <Button variant="outline" size="lg">
                  Contact Studio
                </Button>
              </Link>
            </div>
          </div>

          <div className="relative aspect-[4/5] overflow-hidden bg-[#EFEFEB] lg:col-span-6">
            <Image
              src="/images/brand-story.jpg"
              alt="MIDKNIGHT CIPHER atelier"
              fill
              sizes="(max-width: 1024px) 100vw, 50vw"
              className="object-cover"
            />
          </div>
        </div>
      </section>
    </div>
  );
}

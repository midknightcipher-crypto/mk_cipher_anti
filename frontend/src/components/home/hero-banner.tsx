import Image from "next/image";
import Link from "next/link";
import { ArrowRight } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { HomepageSection } from "@/types/storefront";

export function HeroBannerSection({ section }: { section: HomepageSection }) {
  const banner = section.banner;
  const title = banner?.title ?? section.title ?? "Monochrome, Engineered.";
  const subtitle = banner?.subtitle ?? section.subtitle;
  const ctaLabel = section.cta_label ?? banner?.cta_label ?? "Shop Now";
  const ctaUrl = section.cta_url ?? banner?.cta_url ?? "/collections/new-arrivals";
  const eyebrow =
    typeof section.config.eyebrow === "string"
      ? section.config.eyebrow
      : "Monochrome Menswear";
  const imageUrl = banner?.desktop_image_url ?? "/images/hero-banner.jpg";

  return (
    <section className="relative min-h-[78vh] w-full overflow-hidden bg-obsidian">
      <Image
        src={imageUrl}
        alt={title}
        fill
        priority
        sizes="100vw"
        className="object-cover object-center opacity-90"
      />
      <div
        className="absolute inset-0 bg-gradient-to-r from-obsidian/80 via-obsidian/45 to-obsidian/10"
        aria-hidden="true"
      />

      <div className="container relative flex min-h-[78vh] items-center py-20 lg:py-28">
        <div className="max-w-2xl space-y-7 text-white animate-fade-up">
          <p className="text-[11px] font-medium uppercase tracking-[0.24em] text-neutral-300">
            {eyebrow}
          </p>
          <h1 className="font-display text-5xl font-normal leading-[1.03] tracking-tight sm:text-6xl lg:text-7xl">
            {title}
          </h1>
          {subtitle ? (
            <p className="max-w-lg text-base leading-relaxed text-neutral-200 sm:text-lg">
              {subtitle}
            </p>
          ) : null}
          <div className="flex flex-wrap items-center gap-4 pt-2">
            <Link href={ctaUrl}>
              <Button
                size="lg"
                className="border border-white bg-white px-8 text-obsidian hover:bg-neutral-200"
              >
                {ctaLabel}
                <ArrowRight className="ml-2 h-4 w-4" />
              </Button>
            </Link>
            <Link href="/categories/t-shirts">
              <Button
                variant="outline"
                size="lg"
                className="border-white/60 bg-transparent text-white hover:border-white hover:bg-white/10"
              >
                Explore Essentials
              </Button>
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}

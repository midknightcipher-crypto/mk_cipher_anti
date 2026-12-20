import Image from "next/image";
import Link from "next/link";
import { ArrowRight } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { HomepageSection } from "@/types/storefront";

export function BrandStorySection({ section }: { section: HomepageSection }) {
  const banner = section.banner;
  const eyebrow =
    typeof section.config.eyebrow === "string" ? section.config.eyebrow : "Brand Story";
  const body =
    typeof section.config.body === "string"
      ? section.config.body
      : "MIDKNIGHT CIPHER develops permanent menswear silhouettes grounded in disciplined proportion, dense natural fabrics, and a restrained monochrome palette.";
  const rawHighlights = Array.isArray(section.config.highlights)
    ? (section.config.highlights as Array<{ value?: string; label?: string }>)
    : [];
  const imageUrl = banner?.desktop_image_url ?? "/images/brand-story.jpg";
  const ctaLabel = section.cta_label ?? banner?.cta_label ?? "Discover Our Story";
  const ctaUrl = section.cta_url ?? banner?.cta_url ?? "/about";

  return (
    <section className="border-b border-hairline bg-white">
      <div className="container grid items-center gap-12 py-16 lg:grid-cols-12 lg:py-24">
        <div className="relative aspect-[4/5] w-full overflow-hidden bg-[#EFEFEB] lg:col-span-6">
          <Image
            src={imageUrl}
            alt={section.title ?? "MIDKNIGHT CIPHER atelier"}
            fill
            sizes="(max-width: 1024px) 100vw, 50vw"
            className="object-cover"
          />
        </div>

        <div className="space-y-6 lg:col-span-6 lg:pl-8">
          <p className="text-[11px] font-medium uppercase tracking-[0.2em] text-stone">
            {eyebrow}
          </p>
          <h2 className="font-display text-4xl font-normal leading-tight text-obsidian sm:text-5xl">
            {section.title ?? "About MIDKNIGHT CIPHER"}
          </h2>
          {section.subtitle ? (
            <p className="text-lg leading-relaxed text-charcoal">{section.subtitle}</p>
          ) : null}
          <p className="max-w-xl text-sm leading-relaxed text-stone sm:text-base">{body}</p>

          {rawHighlights.length > 0 ? (
            <div className="grid grid-cols-3 gap-6 border-y border-hairline py-6">
              {rawHighlights.map((item, idx) => (
                <div key={idx}>
                  <p className="font-display text-2xl text-obsidian sm:text-3xl">{item.value}</p>
                  <p className="mt-1 text-[11px] uppercase tracking-[0.1em] text-stone">
                    {item.label}
                  </p>
                </div>
              ))}
            </div>
          ) : null}

          <div className="pt-2">
            <Link href={ctaUrl}>
              <Button variant="outline" size="lg">
                {ctaLabel}
                <ArrowRight className="ml-2 h-4 w-4" />
              </Button>
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}

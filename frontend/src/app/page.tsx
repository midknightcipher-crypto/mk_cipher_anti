import Link from "next/link";

import { BrandStorySection } from "@/components/home/brand-story-section";
import { CategoryGridSection } from "@/components/home/category-grid";
import { FeaturedCollectionsSection } from "@/components/home/featured-collections";
import { HeroBannerSection } from "@/components/home/hero-banner";
import { NewsletterSection } from "@/components/home/newsletter-section";
import { ProductSection } from "@/components/home/product-section";
import { ServicesBenefitsSection } from "@/components/home/services-benefits-section";
import { Button } from "@/components/ui/button";
import { fetchHomepageServer } from "@/lib/storefront-api";
import type { HomepageSection } from "@/types/storefront";

export const dynamic = "force-dynamic";

function renderSection(section: HomepageSection, index: number) {
  const alternatingBg = index % 2 === 0 ? "alabaster" : "white";

  switch (section.section_type) {
    case "hero_banner":
      return <HeroBannerSection key={section.id} section={section} />;

    case "new_arrivals":
      return (
        <ProductSection
          key={section.id}
          section={section}
          background={alternatingBg}
          emptyTitle="New arrivals launching soon"
          emptyDescription="Fresh silhouettes are being prepared by our studio. Subscribe below to be notified first."
        />
      );

    case "trending_products":
      return (
        <ProductSection
          key={section.id}
          section={section}
          background={alternatingBg}
          emptyTitle="Trending edit updating"
          emptyDescription="Pieces appear here dynamically based on catalog highlights and customer activity."
        />
      );

    case "category_grid":
      return <CategoryGridSection key={section.id} section={section} />;

    case "featured_collections":
    case "featured_collection":
      return <FeaturedCollectionsSection key={section.id} section={section} />;

    case "best_sellers":
      return (
        <ProductSection
          key={section.id}
          section={section}
          background={alternatingBg}
          emptyTitle="Best sellers await first orders"
          emptyDescription="This shelf ranks products strictly from verified paid orders. Explore our newest releases in the meantime."
          emptyCtaLabel="Explore New Arrivals"
          emptyCtaHref="/collections/new-arrivals"
        />
      );

    case "recently_viewed":
      return (
        <ProductSection
          key={section.id}
          section={section}
          background={alternatingBg}
          emptyTitle="Your browsing history is empty"
          emptyDescription="Products you view across T-shirts, shirts, and jeans will appear here automatically."
          emptyCtaLabel="Browse Catalog"
          emptyCtaHref="/collections/all"
        />
      );

    case "featured_products":
      return (
        <ProductSection
          key={section.id}
          section={section}
          background={alternatingBg}
          emptyTitle="Curated selection coming soon"
          emptyDescription="Admin-selected featured pieces will appear here once active and in stock."
        />
      );

    case "brand_story":
    case "editorial_split":
      return <BrandStorySection key={section.id} section={section} />;

    case "services_benefits":
      return <ServicesBenefitsSection key={section.id} section={section} />;

    case "newsletter":
      return <NewsletterSection key={section.id} section={section} />;

    default:
      return null;
  }
}

export default async function HomePage() {
  const { data, error } = await fetchHomepageServer();

  if (error || !data) {
    return (
      <section className="container flex min-h-[65vh] flex-col items-center justify-center py-24 text-center">
        <p className="text-[11px] font-medium uppercase tracking-nav text-stone">
          Storefront Unavailable
        </p>
        <h1 className="mt-3 font-display text-4xl font-normal text-obsidian sm:text-5xl">
          We could not load the collection right now
        </h1>
        <p className="mt-4 max-w-md text-sm leading-relaxed text-stone">
          {error ?? "Please refresh in a moment or verify backend service status."}
        </p>
        <div className="mt-8 flex flex-wrap justify-center gap-3">
          <Link href="/">
            <Button>Retry</Button>
          </Link>
          <Link href="/status">
            <Button variant="outline">Check System Status</Button>
          </Link>
        </div>
      </section>
    );
  }

  return <div>{data.sections.map((section, idx) => renderSection(section, idx))}</div>;
}

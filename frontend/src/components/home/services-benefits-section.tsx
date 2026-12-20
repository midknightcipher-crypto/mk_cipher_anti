import { Headphones, RefreshCw, ShieldCheck, Truck } from "lucide-react";

import type { HomepageSection } from "@/types/storefront";

interface BenefitItem {
  icon?: string;
  title?: string;
  description?: string;
}

const DEFAULT_BENEFITS: BenefitItem[] = [
  {
    icon: "shield",
    title: "Secure Payments",
    description: "Encrypted checkout protected by verified Stripe payment processing.",
  },
  {
    icon: "truck",
    title: "Pan-India Shipping",
    description: "Express dispatch with real-time tracking via Shiprocket.",
  },
  {
    icon: "refresh",
    title: "Returns Policy",
    description: "Hassle-free 14-day size exchanges and returns on unworn items.",
  },
  {
    icon: "headphones",
    title: "Customer Support",
    description: "Dedicated assistance Mon–Sat, 10:00–18:00 IST.",
  },
];

function BenefitIcon({ name }: { name?: string }) {
  switch (name) {
    case "truck":
      return <Truck className="h-5 w-5" strokeWidth={1.5} />;
    case "refresh":
      return <RefreshCw className="h-5 w-5" strokeWidth={1.5} />;
    case "headphones":
      return <Headphones className="h-5 w-5" strokeWidth={1.5} />;
    default:
      return <ShieldCheck className="h-5 w-5" strokeWidth={1.5} />;
  }
}

export function ServicesBenefitsSection({ section }: { section: HomepageSection }) {
  const configured = Array.isArray(section.config.items)
    ? (section.config.items as BenefitItem[])
    : DEFAULT_BENEFITS;
  const items = configured.length > 0 ? configured : DEFAULT_BENEFITS;

  return (
    <section className="border-b border-hairline bg-alabaster py-16 lg:py-20">
      <div className="container">
        {section.title ? (
          <div className="mb-10 text-center">
            <h2 className="font-display text-3xl font-normal text-obsidian">{section.title}</h2>
            {section.subtitle ? (
              <p className="mt-1.5 text-sm text-stone">{section.subtitle}</p>
            ) : null}
          </div>
        ) : null}

        <div className="grid gap-px bg-hairline sm:grid-cols-2 lg:grid-cols-4">
          {items.map((item, idx) => (
            <div key={idx} className="flex flex-col items-start gap-4 bg-white p-8">
              <span className="inline-flex h-10 w-10 items-center justify-center border border-hairline text-obsidian">
                <BenefitIcon name={item.icon} />
              </span>
              <h3 className="text-xs font-medium uppercase tracking-nav text-obsidian">
                {item.title}
              </h3>
              <p className="text-sm leading-relaxed text-stone">{item.description}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

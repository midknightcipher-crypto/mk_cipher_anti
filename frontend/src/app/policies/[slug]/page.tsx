import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { SITE_CONFIG } from "@/lib/constants";

export const dynamic = "force-dynamic";

interface PolicyData {
  title?: string;
  review_status?: string;
  last_reviewed?: string;
  seo_description?: string;
  sections?: Array<{ heading: string; body: string }>;
}

const ALLOWED_SLUGS = new Set(["shipping", "returns", "privacy", "terms", "cancellation"]);

async function fetchPolicy(slug: string): Promise<PolicyData | null> {
  if (!ALLOWED_SLUGS.has(slug)) return null;
  try {
    const res = await fetch(`${SITE_CONFIG.apiBaseUrl}/content/pages/policy.${slug}`, {
      cache: "no-store",
    });
    if (!res.ok) return null;
    const body = (await res.json()) as { data?: PolicyData };
    return body.data ?? null;
  } catch {
    return null;
  }
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const policy = await fetchPolicy(slug);
  if (!policy) return { title: "Policy Not Found" };
  return {
    title: policy.title || "Policy",
    description: policy.seo_description || `${SITE_CONFIG.name} ${policy.title || "policy"}.`,
    alternates: { canonical: `/policies/${slug}` },
    openGraph: {
      title: `${policy.title || "Policy"} | ${SITE_CONFIG.name}`,
      description: policy.seo_description || SITE_CONFIG.tagline,
      url: `${SITE_CONFIG.siteUrl}/policies/${slug}`,
    },
  };
}

export default async function PolicyPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const policy = await fetchPolicy(slug);
  if (!policy) notFound();

  const isDraft = policy.review_status !== "final";

  return (
    <div className="container max-w-3xl py-16 lg:py-24">
      <p className="text-[11px] font-medium uppercase tracking-[0.22em] text-stone">
        MIDKNIGHT CIPHER Policies
      </p>
      <h1 className="mt-2 font-display text-4xl font-normal text-obsidian sm:text-5xl">
        {policy.title}
      </h1>

      {isDraft ? (
        <div className="mt-6 border border-obsidian/30 bg-white px-4 py-3 text-xs text-stone">
          <strong className="text-obsidian">Draft for Business Review:</strong> This policy is
          configurable from Admin Site Settings and should be reviewed by legal counsel before live
          commercial launch.
        </div>
      ) : null}

      <div className="mt-10 space-y-8 border-t border-hairline pt-8">
        {(policy.sections ?? []).map((sec) => (
          <section key={sec.heading} className="space-y-2">
            <h2 className="text-xs font-medium uppercase tracking-nav text-obsidian">
              {sec.heading}
            </h2>
            <p className="text-sm leading-relaxed text-stone">{sec.body}</p>
          </section>
        ))}
      </div>

      <nav
        aria-label="Store policies"
        className="mt-12 flex flex-wrap gap-4 border-t border-hairline pt-6 text-xs uppercase tracking-nav text-stone"
      >
        {Array.from(ALLOWED_SLUGS).map((s) => (
          <Link
            key={s}
            href={`/policies/${s}`}
            className={s === slug ? "font-medium text-obsidian underline" : "hover:text-obsidian"}
          >
            {s}
          </Link>
        ))}
      </nav>
    </div>
  );
}

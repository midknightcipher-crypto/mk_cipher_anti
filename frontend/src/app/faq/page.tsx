"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

import { Button } from "@/components/ui/button";
import { apiFetch } from "@/lib/api-client";

interface FaqItem {
  category: string;
  question: string;
  answer: string;
}

export default function FaqPage() {
  const [items, setItems] = useState<FaqItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    void apiFetch<{ items: FaqItem[] }>("/support/faq", { skipAuthRefresh: true })
      .then((res) => setItems(res.items))
      .catch(() => setItems([]))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="container max-w-3xl py-16 lg:py-24">
      <div className="mb-10 border-b border-hairline pb-6">
        <p className="text-[11px] font-medium uppercase tracking-[0.22em] text-stone">
          Customer Support
        </p>
        <h1 className="mt-2 font-display text-4xl font-normal text-obsidian sm:text-5xl">
          Frequently Asked Questions
        </h1>
        <p className="mt-3 text-sm text-stone">
          Answers dynamically synchronized with live MIDKNIGHT CIPHER store policies.
        </p>
      </div>

      {loading ? (
        <div className="space-y-4">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="h-24 animate-pulse bg-neutral-200" />
          ))}
        </div>
      ) : (
        <div className="divide-y divide-hairline border-y border-hairline">
          {items.map((item) => (
            <article key={item.question} className="py-6">
              <p className="text-[10px] font-medium uppercase tracking-nav text-stone">
                {item.category}
              </p>
              <h2 className="mt-1 text-base font-medium text-obsidian">{item.question}</h2>
              <p className="mt-2 text-sm leading-relaxed text-stone">{item.answer}</p>
            </article>
          ))}
        </div>
      )}

      <div className="mt-10 border border-hairline bg-white p-6 text-center">
        <p className="text-sm text-obsidian">Still need help with an order or return?</p>
        <div className="mt-4 flex flex-wrap justify-center gap-3">
          <Link href="/contact">
            <Button>Contact Support</Button>
          </Link>
          <Link href="/account/returns">
            <Button variant="outline">Manage Returns</Button>
          </Link>
        </div>
      </div>
    </div>
  );
}

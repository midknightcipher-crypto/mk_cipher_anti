"use client";

import { useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import type { HomepageSection, NewsletterSubscribeResponse } from "@/types/storefront";

const newsletterSchema = z.object({
  email: z.string().trim().email("Please enter a valid email address."),
});

type NewsletterValues = z.infer<typeof newsletterSchema>;

export function NewsletterSection({ section }: { section: HomepageSection }) {
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null,
  );
  const placeholder =
    typeof section.config.placeholder === "string"
      ? section.config.placeholder
      : "Enter your email address";
  const buttonLabel =
    typeof section.config.button_label === "string" ? section.config.button_label : "Subscribe";

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<NewsletterValues>({
    resolver: zodResolver(newsletterSchema),
    defaultValues: { email: "" },
  });

  const onSubmit = async (values: NewsletterValues) => {
    setFeedback(null);
    try {
      const res = await apiFetch<NewsletterSubscribeResponse>("/newsletter/subscribe", {
        method: "POST",
        body: JSON.stringify({ email: values.email, source: "homepage" }),
      });
      setFeedback({ type: "success", text: res.message });
      if (!res.already_subscribed) reset();
    } catch (err) {
      setFeedback({
        type: "error",
        text: err instanceof ApiClientError ? err.message : "Could not subscribe right now.",
      });
    }
  };

  return (
    <section className="bg-white py-20 lg:py-24">
      <div className="container max-w-2xl text-center">
        <p className="text-[11px] font-medium uppercase tracking-[0.22em] text-stone">
          Dispatch List
        </p>
        <h2 className="mt-3 font-display text-4xl font-normal text-obsidian sm:text-5xl">
          {section.title ?? "Private Releases"}
        </h2>
        <p className="mx-auto mt-3 max-w-md text-sm leading-relaxed text-stone">
          {section.subtitle ??
            "Join our list for early access to limited drops, seasonal lookbooks, and archive restocks."}
        </p>

        <form
          onSubmit={handleSubmit(onSubmit)}
          className="mx-auto mt-8 flex max-w-lg flex-col gap-3 sm:flex-row"
          noValidate
        >
          <div className="flex-1 text-left">
            <Input
              type="email"
              placeholder={placeholder}
              aria-label="Email address"
              className="h-12 bg-alabaster"
              {...register("email")}
            />
            {errors.email ? (
              <p className="mt-1.5 text-xs text-destructive">{errors.email.message}</p>
            ) : null}
          </div>
          <Button type="submit" size="lg" className="h-12 px-8" disabled={isSubmitting}>
            {isSubmitting ? "Subscribing..." : buttonLabel}
          </Button>
        </form>

        {feedback ? (
          <p
            className={`mt-4 text-xs ${
              feedback.type === "success" ? "text-obsidian" : "text-destructive"
            }`}
            role="status"
          >
            {feedback.text}
          </p>
        ) : null}

        <p className="mt-5 text-[11px] text-stone">
          No noise, no third-party sharing. Unsubscribe anytime.
        </p>
      </div>
    </section>
  );
}

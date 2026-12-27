"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import { useAuthStore } from "@/stores/auth-store";
import type { SupportMessageItem } from "@/types/account";
import type { ContactMessageResponse } from "@/types/storefront";

const contactSchema = z.object({
  name: z.string().trim().min(2, "Please enter your name."),
  email: z.string().trim().email("Please enter a valid email address."),
  phone: z.string().trim().optional(),
  subject: z.string().trim().min(3, "Please enter a brief subject."),
  message: z.string().trim().min(10, "Please share at least 10 characters."),
});

type ContactValues = z.infer<typeof contactSchema>;

export default function ContactPage() {
  const user = useAuthStore((s) => s.user);
  const [statusMessage, setStatusMessage] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [myMessages, setMyMessages] = useState<SupportMessageItem[]>([]);

  useEffect(() => {
    if (!user) return;
    void apiFetch<SupportMessageItem[]>("/account/support-messages")
      .then(setMyMessages)
      .catch(() => setMyMessages([]));
  }, [user]);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<ContactValues>({
    resolver: zodResolver(contactSchema),
    defaultValues: { name: "", email: "", phone: "", subject: "", message: "" },
  });

  const onSubmit = async (values: ContactValues) => {
    setStatusMessage(null);
    try {
      const res = await apiFetch<ContactMessageResponse>("/contact", {
        method: "POST",
        skipAuthRefresh: true,
        body: JSON.stringify({
          ...values,
          phone: values.phone || null,
        }),
      });
      setStatusMessage({ type: "success", text: res.message });
      reset();
    } catch (err) {
      if (process.env.NODE_ENV !== "production") {
        console.error("[contact] Submission failed", {
          code: err instanceof ApiClientError ? err.code : "unknown",
          status: err instanceof ApiClientError ? err.status : 0,
          requestId: err instanceof ApiClientError ? err.requestId : null,
        });
      }
      setStatusMessage({
        type: "error",
        text: err instanceof ApiClientError ? err.message : "Could not send message right now.",
      });
    }
  };

  return (
    <div className="container py-16 lg:py-24">
      <div className="grid gap-12 lg:grid-cols-12">
        <div className="space-y-4 lg:col-span-5">
          <p className="text-[11px] font-medium uppercase tracking-[0.22em] text-stone">
            Customer Support
          </p>
          <h1 className="font-display text-4xl font-normal text-obsidian sm:text-5xl">
            Contact Us
          </h1>
          <p className="text-sm leading-relaxed text-stone">
            Have a question about sizing, orders, returns, or upcoming drops? Send us a note and
            our studio team will respond within one business day.
          </p>
          <div className="space-y-2 border-t border-hairline pt-6 text-sm text-charcoal">
            <p>Email: support@midknightcipher.com</p>
            <p className="text-stone">Hours: Mon–Sat, 10:00–18:00 IST</p>
            <Link href="/faq" className="inline-block pt-2 text-xs uppercase tracking-nav text-obsidian underline">
              Browse FAQs →
            </Link>
          </div>
          {user && myMessages.length > 0 ? (
            <div className="space-y-3 border-t border-hairline pt-6">
              <p className="text-[11px] font-medium uppercase tracking-nav text-obsidian">
                Your Support Requests
              </p>
              <ul className="space-y-2 text-xs">
                {myMessages.map((m) => (
                  <li key={m.id} className="border border-hairline bg-white p-3">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium text-obsidian">{m.subject}</span>
                      <Badge variant="outline">{m.status.replace(/_/g, " ")}</Badge>
                    </div>
                    {m.admin_notes ? <p className="mt-1 text-stone">Reply: {m.admin_notes}</p> : null}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </div>

        <form
          onSubmit={handleSubmit(onSubmit)}
          className="space-y-5 border border-hairline bg-white p-8 lg:col-span-7"
          noValidate
        >
          <div className="grid gap-5 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="contact-name">Full Name</Label>
              <Input id="contact-name" {...register("name")} />
              {errors.name ? <p className="text-xs text-destructive">{errors.name.message}</p> : null}
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="contact-email">Email</Label>
              <Input id="contact-email" type="email" {...register("email")} />
              {errors.email ? <p className="text-xs text-destructive">{errors.email.message}</p> : null}
            </div>
          </div>

          <div className="grid gap-5 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="contact-phone">Phone (Optional)</Label>
              <Input id="contact-phone" {...register("phone")} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="contact-subject">Subject</Label>
              <Input id="contact-subject" {...register("subject")} />
              {errors.subject ? <p className="text-xs text-destructive">{errors.subject.message}</p> : null}
            </div>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="contact-message">Message</Label>
            <textarea
              id="contact-message"
              rows={5}
              className="flex w-full border border-input bg-transparent px-3 py-2 text-sm text-obsidian placeholder:text-stone focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
              {...register("message")}
            />
            {errors.message ? <p className="text-xs text-destructive">{errors.message.message}</p> : null}
          </div>

          {statusMessage ? (
            <p
              className={`text-xs ${
                statusMessage.type === "success" ? "text-obsidian" : "text-destructive"
              }`}
              role="status"
            >
              {statusMessage.text}
            </p>
          ) : null}

          <Button type="submit" size="lg" disabled={isSubmitting}>
            {isSubmitting ? "Sending..." : "Send Inquiry"}
          </Button>
        </form>
      </div>
    </div>
  );
}

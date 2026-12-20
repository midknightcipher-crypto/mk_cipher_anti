"use client";

import { useState } from "react";
import Link from "next/link";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import { forgotPasswordSchema, type ForgotPasswordFormValues } from "@/lib/auth-schemas";
import type { AuthMessageResponse } from "@/types/auth";

export default function ForgotPasswordPage() {
  const [serverMessage, setServerMessage] = useState<string | null>(null);
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ForgotPasswordFormValues>({
    resolver: zodResolver(forgotPasswordSchema),
    defaultValues: { email: "" },
  });

  const onSubmit = async (values: ForgotPasswordFormValues) => {
    setServerError(null);
    setServerMessage(null);
    try {
      const res = await apiFetch<AuthMessageResponse>("/auth/forgot-password", {
        method: "POST",
        skipAuthRefresh: true,
        body: JSON.stringify(values),
      });
      setServerMessage(res.message);
    } catch (error) {
      setServerError(
        error instanceof ApiClientError
          ? error.message
          : "Unable to process your request right now.",
      );
    }
  };

  return (
    <div className="container flex min-h-[75vh] items-center justify-center py-16">
      <div className="w-full max-w-md border border-hairline bg-white p-8 md:p-10">
        <div className="mb-8 space-y-2">
          <p className="text-[11px] font-medium uppercase tracking-nav text-stone">
            Account Recovery
          </p>
          <h1 className="font-display text-4xl font-normal text-obsidian">Forgot Password</h1>
          <p className="text-sm text-stone">
            Enter your registered email address and we will send a single-use reset link.
          </p>
        </div>

        {serverMessage ? (
          <div className="mb-6 border border-hairline bg-alabaster px-4 py-3 text-xs text-obsidian">
            {serverMessage}
          </div>
        ) : null}

        {serverError ? (
          <div
            role="alert"
            className="mb-6 border border-obsidian bg-alabaster px-4 py-3 text-xs text-obsidian"
          >
            {serverError}
          </div>
        ) : null}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-5" noValidate>
          <div className="space-y-2">
            <Label htmlFor="email">Email Address</Label>
            <Input
              id="email"
              type="email"
              autoComplete="email"
              placeholder="name@example.com"
              {...register("email")}
            />
            {errors.email ? (
              <p className="text-xs text-destructive">{errors.email.message}</p>
            ) : null}
          </div>

          <Button type="submit" className="w-full" size="lg" disabled={isSubmitting}>
            {isSubmitting ? "Sending Link..." : "Send Reset Link"}
          </Button>
        </form>

        <p className="mt-8 border-t border-hairline pt-6 text-center text-xs text-stone">
          Remember your password?{" "}
          <Link href="/login" className="font-medium text-obsidian underline underline-offset-4">
            Return to sign in
          </Link>
        </p>
      </div>
    </div>
  );
}

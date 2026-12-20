"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import { resetPasswordSchema, type ResetPasswordFormValues } from "@/lib/auth-schemas";
import type { AuthMessageResponse } from "@/types/auth";

function ResetPasswordInner() {
  const searchParams = useSearchParams();
  const initialToken = searchParams.get("token") ?? "";
  const [serverMessage, setServerMessage] = useState<string | null>(null);
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<ResetPasswordFormValues>({
    resolver: zodResolver(resetPasswordSchema),
    defaultValues: { token: initialToken, new_password: "", confirm_password: "" },
  });

  const onSubmit = async (values: ResetPasswordFormValues) => {
    setServerError(null);
    setServerMessage(null);
    try {
      const res = await apiFetch<AuthMessageResponse>("/auth/reset-password", {
        method: "POST",
        skipAuthRefresh: true,
        body: JSON.stringify({
          token: values.token,
          new_password: values.new_password,
        }),
      });
      setServerMessage(res.message);
      reset({ token: "", new_password: "", confirm_password: "" });
    } catch (error) {
      setServerError(
        error instanceof ApiClientError
          ? error.message
          : "Unable to reset your password right now.",
      );
    }
  };

  return (
    <div className="container flex min-h-[75vh] items-center justify-center py-16">
      <div className="w-full max-w-md border border-hairline bg-white p-8 md:p-10">
        <div className="mb-8 space-y-2">
          <p className="text-[11px] font-medium uppercase tracking-nav text-stone">
            Account Security
          </p>
          <h1 className="font-display text-4xl font-normal text-obsidian">Reset Password</h1>
          <p className="text-sm text-stone">
            Choose a new password. All existing sessions will be signed out.
          </p>
        </div>

        {serverMessage ? (
          <div className="mb-6 space-y-4 border border-hairline bg-alabaster p-4 text-xs text-obsidian">
            <p>{serverMessage}</p>
            <Link href="/login" className="inline-block">
              <Button size="sm">Proceed to Sign In</Button>
            </Link>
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

        {!serverMessage ? (
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-5" noValidate>
            <div className="space-y-2">
              <Label htmlFor="token">Reset Token</Label>
              <Input
                id="token"
                autoComplete="off"
                placeholder="Paste the token from your reset email"
                {...register("token")}
              />
              {errors.token ? (
                <p className="text-xs text-destructive">{errors.token.message}</p>
              ) : null}
            </div>

            <div className="space-y-2">
              <Label htmlFor="new_password">New Password</Label>
              <Input
                id="new_password"
                type="password"
                autoComplete="new-password"
                placeholder="Min 8 chars, letter + number"
                {...register("new_password")}
              />
              {errors.new_password ? (
                <p className="text-xs text-destructive">{errors.new_password.message}</p>
              ) : null}
            </div>

            <div className="space-y-2">
              <Label htmlFor="confirm_password">Confirm New Password</Label>
              <Input
                id="confirm_password"
                type="password"
                autoComplete="new-password"
                placeholder="Repeat new password"
                {...register("confirm_password")}
              />
              {errors.confirm_password ? (
                <p className="text-xs text-destructive">{errors.confirm_password.message}</p>
              ) : null}
            </div>

            <Button type="submit" className="w-full" size="lg" disabled={isSubmitting}>
              {isSubmitting ? "Updating Password..." : "Reset Password"}
            </Button>
          </form>
        ) : null}
      </div>
    </div>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense
      fallback={
        <div className="container flex min-h-[75vh] items-center justify-center py-16">
          <div className="h-96 w-full max-w-md animate-pulse border border-hairline bg-white" />
        </div>
      }
    >
      <ResetPasswordInner />
    </Suspense>
  );
}

"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import { loginSchema, type LoginFormValues } from "@/lib/auth-schemas";
import { useAuthStore } from "@/stores/auth-store";
import type { AuthSessionResponse } from "@/types/auth";

function LoginFormInner() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const setUser = useAuthStore((s) => s.setUser);
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: "", password: "" },
  });

  const onSubmit = async (values: LoginFormValues) => {
    setServerError(null);
    try {
      const data = await apiFetch<AuthSessionResponse>("/auth/login", {
        method: "POST",
        body: JSON.stringify(values),
        skipAuthRefresh: true,
      });
      setUser(data.user);
      const next = searchParams.get("next");
      const safeNext = next && next.startsWith("/") && !next.startsWith("//") ? next : "/account";
      router.replace(safeNext);
    } catch (error) {
      if (error instanceof ApiClientError) {
        setServerError(error.message);
      } else {
        setServerError("Unable to sign in right now. Please try again.");
      }
    }
  };

  return (
    <div className="container flex min-h-[75vh] items-center justify-center py-16">
      <div className="w-full max-w-md border border-hairline bg-white p-8 md:p-10">
        <div className="mb-8 space-y-2">
          <p className="text-[11px] font-medium uppercase tracking-nav text-stone">
            Customer Access
          </p>
          <h1 className="font-display text-4xl font-normal text-obsidian">Sign In</h1>
          <p className="text-sm text-stone">
            Access your orders, saved addresses, and account settings.
          </p>
        </div>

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

          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <Label htmlFor="password">Password</Label>
              <Link
                href="/forgot-password"
                className="text-[11px] uppercase tracking-nav text-stone transition-colors hover:text-obsidian"
              >
                Forgot?
              </Link>
            </div>
            <Input
              id="password"
              type="password"
              autoComplete="current-password"
              placeholder="Enter your password"
              {...register("password")}
            />
            {errors.password ? (
              <p className="text-xs text-destructive">{errors.password.message}</p>
            ) : null}
          </div>

          <Button type="submit" className="w-full" size="lg" disabled={isSubmitting}>
            {isSubmitting ? "Signing In..." : "Sign In"}
          </Button>
        </form>

        <p className="mt-8 border-t border-hairline pt-6 text-center text-xs text-stone">
          New to MIDKNIGHT CIPHER?{" "}
          <Link href="/register" className="font-medium text-obsidian underline underline-offset-4">
            Create an account
          </Link>
        </p>
      </div>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense
      fallback={
        <div className="container flex min-h-[75vh] items-center justify-center py-16">
          <div className="h-96 w-full max-w-md animate-pulse border border-hairline bg-white" />
        </div>
      }
    >
      <LoginFormInner />
    </Suspense>
  );
}

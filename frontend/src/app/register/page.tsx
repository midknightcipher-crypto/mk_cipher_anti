"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import { registerSchema, type RegisterFormValues } from "@/lib/auth-schemas";
import { useAuthStore } from "@/stores/auth-store";
import type { AuthSessionResponse } from "@/types/auth";

export default function RegisterPage() {
  const router = useRouter();
  const setUser = useAuthStore((s) => s.setUser);
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterFormValues>({
    resolver: zodResolver(registerSchema),
    defaultValues: {
      first_name: "",
      last_name: "",
      email: "",
      phone: "",
      password: "",
      confirm_password: "",
    },
  });

  const onSubmit = async (values: RegisterFormValues) => {
    setServerError(null);
    try {
      const data = await apiFetch<AuthSessionResponse>("/auth/register", {
        method: "POST",
        skipAuthRefresh: true,
        body: JSON.stringify({
          first_name: values.first_name,
          last_name: values.last_name,
          email: values.email,
          phone: values.phone || null,
          password: values.password,
        }),
      });
      setUser(data.user);
      router.replace("/account");
    } catch (error) {
      if (process.env.NODE_ENV !== "production") {
        console.error("[register] Account creation failed", {
          code: error instanceof ApiClientError ? error.code : "unknown",
          status: error instanceof ApiClientError ? error.status : 0,
          requestId: error instanceof ApiClientError ? error.requestId : null,
        });
      }
      if (error instanceof ApiClientError) {
        setServerError(error.message);
      } else {
        setServerError("Unable to create your account right now. Please try again.");
      }
    }
  };

  return (
    <div className="container flex min-h-[75vh] items-center justify-center py-16">
      <div className="w-full max-w-lg border border-hairline bg-white p-8 md:p-10">
        <div className="mb-8 space-y-2">
          <p className="text-[11px] font-medium uppercase tracking-nav text-stone">
            Join MIDKNIGHT CIPHER
          </p>
          <h1 className="font-display text-4xl font-normal text-obsidian">Create Account</h1>
          <p className="text-sm text-stone">
            Save addresses, manage your profile, and track orders effortlessly.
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
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="first_name">First Name</Label>
              <Input id="first_name" autoComplete="given-name" {...register("first_name")} />
              {errors.first_name ? (
                <p className="text-xs text-destructive">{errors.first_name.message}</p>
              ) : null}
            </div>

            <div className="space-y-2">
              <Label htmlFor="last_name">Last Name</Label>
              <Input id="last_name" autoComplete="family-name" {...register("last_name")} />
              {errors.last_name ? (
                <p className="text-xs text-destructive">{errors.last_name.message}</p>
              ) : null}
            </div>
          </div>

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
            <Label htmlFor="phone">Phone (Optional)</Label>
            <Input id="phone" type="tel" autoComplete="tel" placeholder="+91 98765 43210" {...register("phone")} />
            {errors.phone ? (
              <p className="text-xs text-destructive">{errors.phone.message}</p>
            ) : null}
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="password">Password</Label>
              <Input
                id="password"
                type="password"
                autoComplete="new-password"
                placeholder="Min 8 chars, letter + number"
                {...register("password")}
              />
              {errors.password ? (
                <p className="text-xs text-destructive">{errors.password.message}</p>
              ) : null}
            </div>

            <div className="space-y-2">
              <Label htmlFor="confirm_password">Confirm Password</Label>
              <Input
                id="confirm_password"
                type="password"
                autoComplete="new-password"
                placeholder="Repeat password"
                {...register("confirm_password")}
              />
              {errors.confirm_password ? (
                <p className="text-xs text-destructive">{errors.confirm_password.message}</p>
              ) : null}
            </div>
          </div>

          <Button type="submit" className="w-full" size="lg" disabled={isSubmitting}>
            {isSubmitting ? "Creating Account..." : "Create Account"}
          </Button>
        </form>

        <p className="mt-8 border-t border-hairline pt-6 text-center text-xs text-stone">
          Already have an account?{" "}
          <Link href="/login" className="font-medium text-obsidian underline underline-offset-4">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}

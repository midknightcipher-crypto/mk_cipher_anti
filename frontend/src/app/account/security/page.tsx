"use client";

import { useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import { changePasswordSchema, type ChangePasswordFormValues } from "@/lib/auth-schemas";
import { useAuthStore } from "@/stores/auth-store";
import type { AuthSessionResponse } from "@/types/auth";

export default function ChangePasswordPage() {
  const setUser = useAuthStore((s) => s.setUser);
  const [message, setMessage] = useState<string | null>(null);
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<ChangePasswordFormValues>({
    resolver: zodResolver(changePasswordSchema),
    defaultValues: { current_password: "", new_password: "", confirm_password: "" },
  });

  const onSubmit = async (values: ChangePasswordFormValues) => {
    setMessage(null);
    setServerError(null);
    try {
      const res = await apiFetch<AuthSessionResponse>("/auth/change-password", {
        method: "POST",
        body: JSON.stringify({
          current_password: values.current_password,
          new_password: values.new_password,
        }),
      });
      setUser(res.user);
      reset({ current_password: "", new_password: "", confirm_password: "" });
      setMessage("Password updated. All other active sessions have been signed out.");
    } catch (error) {
      setServerError(
        error instanceof ApiClientError ? error.message : "Unable to change password.",
      );
    }
  };

  return (
    <div className="border border-hairline bg-white p-6 md:p-8">
      <div className="mb-6 border-b border-hairline pb-5">
        <h2 className="font-display text-3xl font-normal text-obsidian">Change Password</h2>
        <p className="mt-1 text-sm text-stone">
          Updating your password signs out all other devices and rotates your session cookies.
        </p>
      </div>

      {message ? (
        <div className="mb-6 border border-hairline bg-alabaster px-4 py-3 text-xs text-obsidian">
          {message}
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

      <form onSubmit={handleSubmit(onSubmit)} className="max-w-md space-y-5" noValidate>
        <div className="space-y-2">
          <Label htmlFor="current_password">Current Password</Label>
          <Input
            id="current_password"
            type="password"
            autoComplete="current-password"
            {...register("current_password")}
          />
          {errors.current_password ? (
            <p className="text-xs text-destructive">{errors.current_password.message}</p>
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
            {...register("confirm_password")}
          />
          {errors.confirm_password ? (
            <p className="text-xs text-destructive">{errors.confirm_password.message}</p>
          ) : null}
        </div>

        <Button type="submit" disabled={isSubmitting}>
          {isSubmitting ? "Updating..." : "Update Password"}
        </Button>
      </form>
    </div>
  );
}

"use client";

import { useEffect, useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import { updateProfileSchema, type UpdateProfileFormValues } from "@/lib/auth-schemas";
import { useAuthStore } from "@/stores/auth-store";
import type { UserProfile } from "@/types/auth";

export default function EditProfilePage() {
  const { user, setUser } = useAuthStore();
  const [message, setMessage] = useState<string | null>(null);
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<UpdateProfileFormValues>({
    resolver: zodResolver(updateProfileSchema),
    defaultValues: {
      first_name: user?.first_name ?? "",
      last_name: user?.last_name ?? "",
      phone: user?.phone ?? "",
    },
  });

  useEffect(() => {
    if (user) {
      reset({
        first_name: user.first_name,
        last_name: user.last_name,
        phone: user.phone ?? "",
      });
    }
  }, [user, reset]);

  const onSubmit = async (values: UpdateProfileFormValues) => {
    setMessage(null);
    setServerError(null);
    try {
      const updated = await apiFetch<UserProfile>("/users/me", {
        method: "PATCH",
        body: JSON.stringify({
          first_name: values.first_name,
          last_name: values.last_name,
          phone: values.phone || null,
        }),
      });
      setUser(updated);
      setMessage("Profile updated successfully.");
    } catch (error) {
      setServerError(
        error instanceof ApiClientError ? error.message : "Could not update profile.",
      );
    }
  };

  return (
    <div className="border border-hairline bg-white p-6 md:p-8">
      <div className="mb-6 border-b border-hairline pb-5">
        <h2 className="font-display text-3xl font-normal text-obsidian">Edit Profile</h2>
        <p className="mt-1 text-sm text-stone">Update your personal contact details.</p>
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

      <form onSubmit={handleSubmit(onSubmit)} className="max-w-xl space-y-5" noValidate>
        <div className="space-y-2">
          <Label htmlFor="email">Email Address (Read-Only)</Label>
          <Input id="email" value={user?.email ?? ""} disabled />
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-2">
            <Label htmlFor="first_name">First Name</Label>
            <Input id="first_name" {...register("first_name")} />
            {errors.first_name ? (
              <p className="text-xs text-destructive">{errors.first_name.message}</p>
            ) : null}
          </div>
          <div className="space-y-2">
            <Label htmlFor="last_name">Last Name</Label>
            <Input id="last_name" {...register("last_name")} />
            {errors.last_name ? (
              <p className="text-xs text-destructive">{errors.last_name.message}</p>
            ) : null}
          </div>
        </div>

        <div className="space-y-2">
          <Label htmlFor="phone">Phone</Label>
          <Input id="phone" type="tel" {...register("phone")} />
          {errors.phone ? <p className="text-xs text-destructive">{errors.phone.message}</p> : null}
        </div>

        <Button type="submit" disabled={isSubmitting}>
          {isSubmitting ? "Saving..." : "Save Changes"}
        </Button>
      </form>
    </div>
  );
}

"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Bell, Clock, Heart, MapPin, Package, RotateCcw, Star } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import { useAuthStore } from "@/stores/auth-store";
import type { AccountSummary } from "@/types/account";
import type { AuthMessageResponse } from "@/types/auth";

export default function AccountOverviewPage() {
  const user = useAuthStore((s) => s.user);
  const [summary, setSummary] = useState<AccountSummary | null>(null);
  const [resendState, setResendState] = useState<{
    loading: boolean;
    message: string | null;
    error: string | null;
  }>({ loading: false, message: null, error: null });

  useEffect(() => {
    if (!user) return;
    void apiFetch<AccountSummary>("/account/summary")
      .then(setSummary)
      .catch(() => null);
  }, [user]);

  if (!user) return null;

  const handleResendVerification = async () => {
    setResendState({ loading: true, message: null, error: null });
    try {
      const res = await apiFetch<AuthMessageResponse>("/auth/resend-verification", {
        method: "POST",
      });
      setResendState({ loading: false, message: res.message, error: null });
    } catch (error) {
      setResendState({
        loading: false,
        message: null,
        error:
          error instanceof ApiClientError
            ? error.message
            : "Could not send verification email right now.",
      });
    }
  };

  const statCards = [
    { label: "Total Orders", value: summary?.order_count ?? "—", href: "/account/orders", icon: Package },
    { label: "Wishlist Items", value: summary?.wishlist_count ?? "—", href: "/account/wishlist", icon: Heart },
    { label: "Unread Alerts", value: summary?.unread_notifications_count ?? "—", href: "/account/notifications", icon: Bell },
    { label: "Saved Addresses", value: summary?.address_count ?? "—", href: "/account/addresses", icon: MapPin },
    { label: "My Reviews", value: summary?.review_count ?? "—", href: "/account/reviews", icon: Star },
    { label: "Return Requests", value: summary?.return_count ?? "—", href: "/account/returns", icon: RotateCcw },
    { label: "Recently Viewed", value: summary?.recently_viewed_count ?? "—", href: "/account/recently-viewed", icon: Clock },
  ];

  return (
    <div className="space-y-6">
      {!user.is_email_verified ? (
        <div className="flex flex-col justify-between gap-4 border border-obsidian bg-white p-6 sm:flex-row sm:items-center">
          <div className="space-y-1">
            <p className="text-xs font-medium uppercase tracking-nav text-obsidian">
              Verify Your Email
            </p>
            <p className="text-sm text-stone">
              Confirm <span className="text-obsidian">{user.email}</span> to secure your account.
            </p>
            {resendState.message ? (
              <p className="text-xs text-obsidian">{resendState.message}</p>
            ) : null}
            {resendState.error ? (
              <p className="text-xs text-destructive">{resendState.error}</p>
            ) : null}
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={() => void handleResendVerification()}
            disabled={resendState.loading}
          >
            {resendState.loading ? "Sending..." : "Resend Link"}
          </Button>
        </div>
      ) : null}

      <div className="border border-hairline bg-white p-6 md:p-8">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-hairline pb-5">
          <div>
            <h2 className="font-display text-3xl font-normal text-obsidian">
              {user.first_name} {user.last_name}
            </h2>
            <p className="mt-1 text-sm text-stone">{user.email}</p>
          </div>
          <Badge variant={user.is_email_verified ? "default" : "outline"}>
            {user.is_email_verified ? "Email Verified" : "Unverified"}
          </Badge>
        </div>

        <dl className="grid gap-6 pt-6 sm:grid-cols-3">
          <div>
            <dt className="text-[11px] uppercase tracking-nav text-stone">Phone</dt>
            <dd className="mt-1 text-sm text-obsidian">{user.phone || "Not added"}</dd>
          </div>
          <div>
            <dt className="text-[11px] uppercase tracking-nav text-stone">Active Orders</dt>
            <dd className="mt-1 text-sm text-obsidian">{summary?.active_orders_count ?? 0}</dd>
          </div>
          <div>
            <dt className="text-[11px] uppercase tracking-nav text-stone">Member Since</dt>
            <dd className="mt-1 text-sm text-obsidian">
              {new Date(user.created_at).toLocaleDateString("en-IN")}
            </dd>
          </div>
        </dl>
      </div>

      {/* Dashboard Summary Grid */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {statCards.map((card) => {
          const Icon = card.icon;
          return (
            <Link
              key={card.href}
              href={card.href}
              className="group border border-hairline bg-white p-5 transition-colors hover:border-obsidian"
            >
              <div className="flex items-center justify-between text-stone">
                <span className="text-[10px] font-medium uppercase tracking-nav">{card.label}</span>
                <Icon className="h-4 w-4 text-obsidian/70" />
              </div>
              <p className="mt-3 font-display text-3xl text-obsidian">{card.value}</p>
            </Link>
          );
        })}
      </div>
    </div>
  );
}

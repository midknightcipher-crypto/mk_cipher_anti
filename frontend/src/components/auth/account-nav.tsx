"use client";

import { useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Bell,
  Clock,
  Heart,
  KeyRound,
  LogOut,
  MapPin,
  Package,
  RotateCcw,
  Star,
  Truck,
  User,
} from "lucide-react";

import { cn } from "@/lib/utils";
import { useAuthStore } from "@/stores/auth-store";

const ACCOUNT_LINKS = [
  { href: "/account", label: "Dashboard", icon: User },
  { href: "/account/orders", label: "My Orders", icon: Package },
  { href: "/account/track", label: "Track Order", icon: Truck },
  { href: "/account/wishlist", label: "My Wishlist", icon: Heart },
  { href: "/account/recently-viewed", label: "Recently Viewed", icon: Clock },
  { href: "/account/reviews", label: "My Reviews", icon: Star },
  { href: "/account/returns", label: "Return Requests", icon: RotateCcw },
  { href: "/account/notifications", label: "Notifications", icon: Bell },
  { href: "/account/addresses", label: "My Addresses", icon: MapPin },
  { href: "/account/profile", label: "Edit Profile", icon: User },
  { href: "/account/security", label: "Change Password", icon: KeyRound },
] as const;

export function AccountNav() {
  const pathname = usePathname();
  const router = useRouter();
  const logout = useAuthStore((s) => s.logout);
  const [signingOut, setSigningOut] = useState(false);

  const handleLogout = async () => {
    setSigningOut(true);
    try {
      await logout();
      router.replace("/login");
    } finally {
      setSigningOut(false);
    }
  };

  return (
    <nav className="border border-hairline bg-white" aria-label="Account navigation">
      <div className="flex flex-col divide-y divide-hairline">
        {ACCOUNT_LINKS.map((item) => {
          const active = pathname === item.href;
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "flex items-center gap-3 px-5 py-3 text-xs uppercase tracking-nav transition-colors",
                active
                  ? "bg-obsidian font-medium text-white"
                  : "text-charcoal hover:bg-alabaster",
              )}
            >
              <Icon className="h-4 w-4 shrink-0" />
              {item.label}
            </Link>
          );
        })}
        <button
          type="button"
          onClick={() => void handleLogout()}
          disabled={signingOut}
          className="flex w-full items-center gap-3 px-5 py-3 text-left text-xs uppercase tracking-nav text-stone transition-colors hover:bg-alabaster hover:text-obsidian disabled:opacity-50"
        >
          <LogOut className="h-4 w-4 shrink-0" />
          {signingOut ? "Signing Out..." : "Sign Out"}
        </button>
      </div>
    </nav>
  );
}

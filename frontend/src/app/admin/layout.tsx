"use client";

import { useEffect } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  BarChart3,
  CreditCard,
  FolderKanban,
  Layers,
  LayoutTemplate,
  Mail,
  Package,
  RotateCcw,
  ShieldCheck,
  ShoppingBag,
  Star,
  Tag,
  Truck,
  Users,
  Warehouse,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { useAuthStore } from "@/stores/auth-store";

interface NavItem {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  perms: string[];
}

const ADMIN_NAV: NavItem[] = [
  { href: "/admin", label: "Dashboard", icon: BarChart3, perms: [] },
  { href: "/admin/products", label: "Products", icon: Package, perms: ["catalog.read"] },
  { href: "/admin/collections", label: "Collections", icon: FolderKanban, perms: ["catalog.read"] },
  { href: "/admin/taxonomy", label: "Categories & Specs", icon: Layers, perms: ["catalog.read"] },
  { href: "/admin/inventory", label: "Inventory", icon: Warehouse, perms: ["inventory.read"] },
  { href: "/admin/orders", label: "Orders", icon: ShoppingBag, perms: ["orders.read"] },
  { href: "/admin/payments", label: "Payments & Refunds", icon: CreditCard, perms: ["payments.read"] },
  { href: "/admin/shipments", label: "Shipments", icon: Truck, perms: ["shipments.read"] },
  { href: "/admin/customers", label: "Customers", icon: Users, perms: ["customers.read"] },
  { href: "/admin/coupons", label: "Coupons", icon: Tag, perms: ["coupons.write"] },
  { href: "/admin/content", label: "Content & Settings", icon: LayoutTemplate, perms: ["content.write", "settings.write"] },
  { href: "/admin/reviews", label: "Reviews", icon: Star, perms: ["reviews.moderate"] },
  { href: "/admin/returns", label: "Returns", icon: RotateCcw, perms: ["returns.write"] },
  { href: "/admin/support", label: "Support & Newsletter", icon: Mail, perms: ["support.write"] },
  { href: "/admin/activity-logs", label: "Activity Logs", icon: Activity, perms: ["audit.read"] },
  { href: "/admin/roles", label: "Roles & Staff", icon: ShieldCheck, perms: ["roles.manage"] },
];

const ADMIN_ROLES = new Set([
  "super_admin",
  "admin",
  "product_manager",
  "inventory_manager",
  "order_manager",
  "customer_support",
  "staff",
]);

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, initialized, loading, fetchMe } = useAuthStore();

  useEffect(() => {
    if (!initialized) void fetchMe();
  }, [initialized, fetchMe]);

  useEffect(() => {
    if (initialized && !user) {
      router.replace(`/login?next=${encodeURIComponent(pathname)}`);
    }
  }, [initialized, user, pathname, router]);

  if (!initialized || loading) {
    return (
      <div className="container py-16">
        <div className="h-10 w-64 animate-pulse bg-neutral-200" />
        <div className="mt-8 h-96 animate-pulse bg-neutral-200" />
      </div>
    );
  }

  if (!user) return null;

  const isPrivileged = user.roles.includes("super_admin") || user.roles.includes("admin");
  const isAuthorized = isPrivileged || user.roles.some((r) => ADMIN_ROLES.has(r));

  if (!isAuthorized) {
    return (
      <div className="container flex min-h-[60vh] flex-col items-center justify-center py-20 text-center">
        <p className="text-[11px] font-medium uppercase tracking-nav text-stone">
          Access Restricted
        </p>
        <h1 className="mt-2 font-display text-4xl font-normal text-obsidian">
          Admin Permission Required
        </h1>
        <p className="mt-3 max-w-md text-sm text-stone">
          Your account ({user.email}) does not hold an admin or staff role.
        </p>
        <Link href="/" className="mt-6">
          <Button variant="outline">Return to Storefront</Button>
        </Link>
      </div>
    );
  }

  const visibleNav = ADMIN_NAV.filter((item) => {
    if (isPrivileged || item.perms.length === 0) return true;
    return item.perms.some((p) => user.permissions.includes(p));
  });

  return (
    <div className="min-h-screen bg-[#F7F6F2]">
      <div className="container py-8 lg:py-10">
        <div className="mb-8 flex flex-wrap items-end justify-between gap-4 border-b border-hairline pb-5">
          <div>
            <p className="text-[11px] font-medium uppercase tracking-[0.22em] text-stone">
              MIDKNIGHT CIPHER · Admin Console
            </p>
            <h1 className="mt-1 font-display text-4xl font-normal text-obsidian">
              Operations &amp; Analytics
            </h1>
          </div>
          <div className="flex items-center gap-3 text-xs text-stone">
            <span>
              {user.email} ({user.roles.join(", ")})
            </span>
            <Link href="/" className="uppercase tracking-nav text-obsidian underline">
              Storefront
            </Link>
          </div>
        </div>

        <div className="grid gap-8 lg:grid-cols-12">
          <aside className="lg:col-span-3 xl:col-span-2">
            <nav
              className="border border-hairline bg-white lg:sticky lg:top-24"
              aria-label="Admin navigation"
            >
              <div className="flex flex-col divide-y divide-hairline">
                {visibleNav.map((item) => {
                  const active =
                    item.href === "/admin" ? pathname === "/admin" : pathname.startsWith(item.href);
                  const Icon = item.icon;
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      className={`flex items-center gap-2.5 px-4 py-2.5 text-[11px] uppercase tracking-nav transition-colors ${
                        active
                          ? "bg-obsidian font-medium text-white"
                          : "text-charcoal hover:bg-alabaster"
                      }`}
                    >
                      <Icon className="h-3.5 w-3.5 shrink-0" />
                      <span className="truncate">{item.label}</span>
                    </Link>
                  );
                })}
              </div>
            </nav>
          </aside>

          <section aria-label="Admin content" className="min-w-0 lg:col-span-9 xl:col-span-10">{children}</section>
        </div>
      </div>
    </div>
  );
}

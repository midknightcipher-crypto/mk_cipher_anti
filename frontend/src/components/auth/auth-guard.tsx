"use client";

import { useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";

import { useAuthStore } from "@/stores/auth-store";

export function AuthGuard({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const { user, initialized, loading, fetchMe } = useAuthStore();

  useEffect(() => {
    if (!initialized) {
      void fetchMe();
    }
  }, [initialized, fetchMe]);

  useEffect(() => {
    if (initialized && !loading && !user) {
      const next = encodeURIComponent(pathname || "/account");
      router.replace(`/login?next=${next}`);
    }
  }, [initialized, loading, user, pathname, router]);

  if (!initialized || loading || !user) {
    return (
      <div className="container py-20">
        <div className="space-y-4">
          <div className="h-8 w-48 animate-pulse bg-secondary" />
          <div className="h-4 w-72 animate-pulse bg-secondary" />
          <div className="mt-8 h-48 w-full animate-pulse border border-hairline bg-white" />
        </div>
      </div>
    );
  }

  return <>{children}</>;
}

import { AccountNav } from "@/components/auth/account-nav";
import { AuthGuard } from "@/components/auth/auth-guard";

export default function AccountLayout({ children }: { children: React.ReactNode }) {
  return (
    <AuthGuard>
      <div className="container py-12 lg:py-16">
        <div className="mb-10 border-b border-hairline pb-6">
          <p className="text-[11px] font-medium uppercase tracking-nav text-stone">
            Customer Portal
          </p>
          <h1 className="mt-1 font-display text-4xl font-normal text-obsidian sm:text-5xl">
            My Account
          </h1>
        </div>

        <div className="grid gap-8 lg:grid-cols-12">
          <aside className="lg:col-span-3">
            <AccountNav />
          </aside>
          <section className="lg:col-span-9">{children}</section>
        </div>
      </div>
    </AuthGuard>
  );
}

"use client";

import { FormEvent, useEffect, useRef, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Clock, Heart, Menu, Search, ShoppingBag, User, X } from "lucide-react";

import { AnnouncementBar } from "@/components/layout/announcement-bar";
import { CartDrawer } from "@/components/cart/cart-drawer";
import { apiFetch } from "@/lib/api-client";
import { PRIMARY_NAV, SITE_CONFIG } from "@/lib/constants";
import { formatMoney } from "@/lib/format";
import { useAuthStore } from "@/stores/auth-store";
import { useCartStore } from "@/stores/cart-store";
import { useWishlistStore } from "@/stores/wishlist-store";
import type {
  RecentSearchItem,
  SearchSuggestionsResponse,
  StorefrontChrome,
} from "@/types/storefront";

interface SiteHeaderProps {
  chrome: StorefrontChrome | null;
}

export function SiteHeader({ chrome }: SiteHeaderProps) {
  const router = useRouter();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [searchText, setSearchText] = useState("");
  const [suggestions, setSuggestions] = useState<SearchSuggestionsResponse | null>(null);
  const [recentSearches, setRecentSearches] = useState<RecentSearchItem[]>([]);
  const [loadingSuggest, setLoadingSuggest] = useState(false);
  const searchInputRef = useRef<HTMLInputElement>(null);

  const { user, initialized, fetchMe } = useAuthStore();
  const { cart, initialized: cartInit, fetchCart, openDrawer } = useCartStore();
  const { data: wishlist, fetchWishlist, resetWishlist } = useWishlistStore();

  useEffect(() => {
    if (!initialized) {
      void fetchMe();
    }
  }, [initialized, fetchMe]);

  useEffect(() => {
    if (!cartInit) {
      void fetchCart();
    }
  }, [cartInit, fetchCart]);

  useEffect(() => {
    if (user) {
      void fetchWishlist();
    } else if (initialized) {
      resetWishlist();
    }
  }, [user, initialized, fetchWishlist, resetWishlist]);

  useEffect(() => {
    if (!searchOpen) return;
    searchInputRef.current?.focus();
    void apiFetch<RecentSearchItem[]>("/search/recent?limit=6", { skipAuthRefresh: true })
      .then(setRecentSearches)
      .catch(() => setRecentSearches([]));
  }, [searchOpen]);

  // Debounced live autocomplete suggestions
  useEffect(() => {
    if (!searchOpen) return;
    const trimmed = searchText.trim();
    const timer = setTimeout(() => {
      setLoadingSuggest(true);
      void apiFetch<SearchSuggestionsResponse>(
        `/search/suggestions?q=${encodeURIComponent(trimmed)}&limit=5`,
        { skipAuthRefresh: true },
      )
        .then(setSuggestions)
        .catch(() => setSuggestions(null))
        .finally(() => setLoadingSuggest(false));
    }, 180);
    return () => clearTimeout(timer);
  }, [searchOpen, searchText]);

  const navItems = [
    { label: "New Arrivals", href: "/collections/new-arrivals" },
    ...(chrome?.nav_categories.length
      ? chrome.nav_categories.map((cat) => ({
          label: cat.name,
          href: `/categories/${cat.slug}`,
        }))
      : PRIMARY_NAV.slice(1)),
  ];

  const executeSearch = (raw: string) => {
    const query = raw.trim();
    setSearchOpen(false);
    setMobileOpen(false);
    if (query) {
      void apiFetch("/search/recent", {
        method: "POST",
        body: JSON.stringify({ query }),
        skipAuthRefresh: true,
      }).catch(() => undefined);
      router.push(`/search?q=${encodeURIComponent(query)}`);
    } else {
      router.push("/search");
    }
  };

  const handleSearchSubmit = (e: FormEvent) => {
    e.preventDefault();
    executeSearch(searchText);
  };

  const handleClearRecent = async () => {
    await apiFetch("/search/recent", { method: "DELETE", skipAuthRefresh: true }).catch(
      () => undefined,
    );
    setRecentSearches([]);
  };

  return (
    <>
      {chrome ? <AnnouncementBar announcement={chrome.announcement} /> : null}

      <header className="sticky top-0 z-40 w-full border-b border-hairline bg-alabaster/95 backdrop-blur-md">
        <div className="container flex h-16 items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <button
              type="button"
              className="inline-flex h-10 w-10 items-center justify-center text-obsidian transition-colors hover:bg-secondary lg:hidden"
              onClick={() => setMobileOpen((prev) => !prev)}
              aria-expanded={mobileOpen}
              aria-label={mobileOpen ? "Close menu" : "Open menu"}
            >
              {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>

            <Link
              href="/"
              className="font-display text-lg font-medium uppercase tracking-brand text-obsidian transition-opacity hover:opacity-75 sm:text-xl"
            >
              {chrome?.footer.brand_name ?? SITE_CONFIG.name}
            </Link>
          </div>

          <nav className="hidden items-center gap-8 lg:flex" aria-label="Primary navigation">
            {navItems.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className="text-[11px] font-medium uppercase tracking-nav text-charcoal transition-colors hover:text-stone"
              >
                {item.label}
              </Link>
            ))}
          </nav>

          <div className="flex items-center gap-1 sm:gap-2">
            <button
              type="button"
              onClick={() => setSearchOpen((prev) => !prev)}
              aria-label="Search catalog"
              aria-expanded={searchOpen}
              className="inline-flex h-9 w-9 items-center justify-center text-obsidian transition-colors hover:bg-secondary"
            >
              <Search className="h-[18px] w-[18px]" strokeWidth={1.6} />
            </button>

            <Link
              href="/wishlist"
              aria-label={`Wishlist (${wishlist.count})`}
              className="relative inline-flex h-9 w-9 items-center justify-center text-obsidian transition-colors hover:bg-secondary"
            >
              <Heart className="h-[18px] w-[18px]" strokeWidth={1.6} />
              {wishlist.count > 0 ? (
                <span className="absolute right-1 top-1 flex h-4 min-w-4 items-center justify-center bg-obsidian px-1 text-[9px] font-medium text-white">
                  {wishlist.count > 99 ? "99+" : wishlist.count}
                </span>
              ) : null}
            </Link>

            <Link
              href={user ? "/account" : "/login"}
              aria-label={user ? "My account" : "Sign in"}
              className="inline-flex h-9 items-center gap-1.5 px-2 text-obsidian transition-colors hover:bg-secondary"
            >
              <User className="h-[18px] w-[18px]" strokeWidth={1.6} />
              {user ? (
                <span className="hidden text-[10px] font-medium uppercase tracking-nav xl:inline">
                  {user.first_name}
                </span>
              ) : null}
            </Link>

            <button
              type="button"
              onClick={openDrawer}
              aria-label={`Shopping bag (${cart.item_count})`}
              className="relative inline-flex h-9 w-9 items-center justify-center text-obsidian transition-colors hover:bg-secondary"
            >
              <ShoppingBag className="h-[18px] w-[18px]" strokeWidth={1.6} />
              {cart.item_count > 0 ? (
                <span className="absolute right-1 top-1 flex h-4 min-w-4 items-center justify-center bg-obsidian px-1 text-[9px] font-medium text-white">
                  {cart.item_count > 99 ? "99+" : cart.item_count}
                </span>
              ) : null}
            </button>
          </div>
        </div>

        {searchOpen ? (
          <div className="border-t border-hairline bg-white shadow-lg">
            <div className="container py-4">
              <form
                onSubmit={handleSearchSubmit}
                className="flex items-center gap-3 border-b border-obsidian pb-2.5"
                role="search"
              >
                <Search className="h-4 w-4 shrink-0 text-stone" />
                <input
                  ref={searchInputRef}
                  type="search"
                  value={searchText}
                  onChange={(e) => setSearchText(e.target.value)}
                  placeholder="Search by product name, SKU, category, or description..."
                  className="w-full bg-transparent text-sm text-obsidian placeholder:text-stone focus:outline-none"
                />
                {searchText ? (
                  <button
                    type="button"
                    onClick={() => setSearchText("")}
                    aria-label="Clear search text"
                    className="text-[11px] uppercase tracking-nav text-stone hover:text-obsidian"
                  >
                    Clear
                  </button>
                ) : null}
                <button
                  type="submit"
                  className="border border-obsidian bg-obsidian px-5 py-2 text-[11px] font-medium uppercase tracking-nav text-white transition-opacity hover:opacity-85"
                >
                  Search
                </button>
                <button
                  type="button"
                  onClick={() => setSearchOpen(false)}
                  aria-label="Close search"
                  className="inline-flex h-8 w-8 items-center justify-center text-stone hover:text-obsidian"
                >
                  <X className="h-4 w-4" />
                </button>
              </form>

              <div className="mt-4 grid gap-6 md:grid-cols-12">
                <div className="space-y-4 md:col-span-4">
                  {recentSearches.length > 0 ? (
                    <div>
                      <div className="mb-2 flex items-center justify-between">
                        <p className="text-[10px] font-medium uppercase tracking-nav text-stone">
                          Recent Searches
                        </p>
                        <button
                          type="button"
                          onClick={() => void handleClearRecent()}
                          className="text-[10px] uppercase tracking-nav text-stone underline hover:text-obsidian"
                        >
                          Clear
                        </button>
                      </div>
                      <ul className="space-y-1.5">
                        {recentSearches.map((item) => (
                          <li key={item.id}>
                            <button
                              type="button"
                              onClick={() => {
                                setSearchText(item.query);
                                executeSearch(item.query);
                              }}
                              className="inline-flex items-center gap-2 text-xs text-charcoal hover:text-obsidian hover:underline"
                            >
                              <Clock className="h-3 w-3 text-stone" />
                              {item.query}
                            </button>
                          </li>
                        ))}
                      </ul>
                    </div>
                  ) : null}

                  {suggestions?.popular_terms.length ? (
                    <div>
                      <p className="mb-2 text-[10px] font-medium uppercase tracking-nav text-stone">
                        Popular Searches
                      </p>
                      <div className="flex flex-wrap gap-1.5">
                        {suggestions.popular_terms.map((term) => (
                          <button
                            key={term}
                            type="button"
                            onClick={() => {
                              setSearchText(term);
                              executeSearch(term);
                            }}
                            className="border border-hairline px-2.5 py-1 text-[11px] text-charcoal hover:border-obsidian hover:text-obsidian"
                          >
                            {term}
                          </button>
                        ))}
                      </div>
                    </div>
                  ) : null}
                </div>

                <div className="md:col-span-8">
                  {loadingSuggest ? (
                    <p className="text-xs text-stone">Searching suggestions...</p>
                  ) : searchText.trim() && suggestions ? (
                    <div className="space-y-4">
                      {suggestions.categories.length > 0 ? (
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-[10px] uppercase tracking-nav text-stone">
                            Categories:
                          </span>
                          {suggestions.categories.map((cat) => (
                            <Link
                              key={cat.id}
                              href={
                                cat.parent_slug
                                  ? `/categories/${cat.parent_slug}?subcategory=${cat.slug}`
                                  : `/categories/${cat.slug}`
                              }
                              onClick={() => setSearchOpen(false)}
                              className="border border-hairline px-2.5 py-1 text-[11px] text-obsidian hover:border-obsidian"
                            >
                              {cat.name}
                            </Link>
                          ))}
                        </div>
                      ) : null}

                      {suggestions.products.length > 0 ? (
                        <div className="grid gap-3 sm:grid-cols-2">
                          {suggestions.products.map((prod) => (
                            <Link
                              key={prod.id}
                              href={`/products/${prod.slug}`}
                              onClick={() => setSearchOpen(false)}
                              className="flex items-center gap-3 border border-hairline p-2 transition-colors hover:border-obsidian"
                            >
                              <div className="relative h-14 w-11 shrink-0 overflow-hidden bg-[#EFEFEB]">
                                {prod.image_url ? (
                                  <Image
                                    src={prod.image_url}
                                    alt={prod.name}
                                    fill
                                    sizes="44px"
                                    className="object-cover"
                                  />
                                ) : null}
                              </div>
                              <div className="min-w-0">
                                <p className="truncate text-xs font-medium text-obsidian">
                                  {prod.name}
                                </p>
                                <p className="text-[10px] text-stone">
                                  {prod.category_name}
                                  {prod.sku_prefix ? ` · ${prod.sku_prefix}` : ""}
                                </p>
                                <p className="text-xs font-medium text-obsidian">
                                  {formatMoney(prod.price_minor, prod.currency)}
                                </p>
                              </div>
                            </Link>
                          ))}
                        </div>
                      ) : (
                        <p className="text-xs text-stone">
                          No instant matches for “{searchText.trim()}”. Press Enter to view full search.
                        </p>
                      )}
                    </div>
                  ) : null}
                </div>
              </div>
            </div>
          </div>
        ) : null}

        {mobileOpen ? (
          <div className="border-t border-hairline bg-white lg:hidden">
            <div className="container py-5">
              <form onSubmit={handleSearchSubmit} className="mb-4 flex border border-hairline">
                <input
                  type="search"
                  value={searchText}
                  onChange={(e) => setSearchText(e.target.value)}
                  placeholder="Search name, SKU, category..."
                  className="flex-1 bg-transparent px-3 py-2.5 text-sm text-obsidian placeholder:text-stone focus:outline-none"
                />
                <button
                  type="submit"
                  aria-label="Submit search"
                  className="border-l border-hairline px-3 text-obsidian"
                >
                  <Search className="h-4 w-4" />
                </button>
              </form>

              <nav className="flex flex-col" aria-label="Mobile navigation">
                {navItems.map((item) => (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={() => setMobileOpen(false)}
                    className="border-b border-hairline py-3.5 text-xs font-medium uppercase tracking-nav text-obsidian"
                  >
                    {item.label}
                  </Link>
                ))}
                <Link
                  href="/wishlist"
                  onClick={() => setMobileOpen(false)}
                  className="border-b border-hairline py-3.5 text-xs font-medium uppercase tracking-nav text-obsidian"
                >
                  Wishlist ({wishlist.count})
                </Link>
                <Link
                  href={user ? "/account" : "/login"}
                  onClick={() => setMobileOpen(false)}
                  className="py-3.5 text-xs font-medium uppercase tracking-nav text-obsidian"
                >
                  {user ? `My Account (${user.first_name})` : "Sign In / Register"}
                </Link>
              </nav>
            </div>
          </div>
        ) : null}
      </header>

      <CartDrawer />
    </>
  );
}

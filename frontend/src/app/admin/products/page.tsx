"use client";

import { useCallback, useEffect, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { Archive, Edit, ExternalLink, Plus, Search } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import { formatMoney } from "@/lib/format";
import type { AdminProductListResponse } from "@/types/admin-catalog";

export default function AdminProductsPage() {
  const [data, setData] = useState<AdminProductListResponse | null>(null);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const loadProducts = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const qs = new URLSearchParams();
      if (search.trim()) qs.set("search", search.trim());
      if (statusFilter !== "all") qs.set("status", statusFilter);
      qs.set("page", String(page));
      qs.set("page_size", "20");
      const res = await apiFetch<AdminProductListResponse>(`/admin/products?${qs.toString()}`);
      setData(res);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to load products.");
    } finally {
      setLoading(false);
    }
  }, [search, statusFilter, page]);

  useEffect(() => {
    void loadProducts();
  }, [loadProducts]);

  const handleArchive = async (id: string, name: string) => {
    if (
      !window.confirm(
        `Archive "${name}"? It will be hidden from the storefront while preserving all historical order records.`,
      )
    ) {
      return;
    }
    setBusyId(id);
    try {
      await apiFetch(`/admin/products/${id}`, { method: "DELETE" });
      await loadProducts();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not archive product.");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div className="flex flex-1 flex-wrap items-center gap-3">
          <div className="relative w-full max-w-xs">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-stone" />
            <Input
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Search name, slug, SKU..."
              className="bg-white pl-9"
            />
          </div>

          <select
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
            aria-label="Filter by status"
            className="h-10 border border-hairline bg-white px-3 text-xs text-obsidian focus:border-obsidian focus:outline-none"
          >
            <option value="all">All Active &amp; Draft</option>
            <option value="active">Active</option>
            <option value="draft">Draft</option>
            <option value="archived">Archived</option>
          </select>
        </div>

        <Link href="/admin/products/new">
          <Button className="gap-2">
            <Plus className="h-4 w-4" />
            Add Product
          </Button>
        </Link>
      </div>

      {error ? (
        <div className="border border-destructive/40 bg-white px-4 py-3 text-xs text-destructive">
          {error}
        </div>
      ) : null}

      <div className="overflow-x-auto border border-hairline bg-white">
        <table className="w-full min-w-[760px] text-left text-xs">
          <thead className="border-b border-hairline bg-alabaster text-[10px] uppercase tracking-nav text-stone">
            <tr>
              <th className="px-4 py-3.5">Product</th>
              <th className="px-4 py-3.5">Category</th>
              <th className="px-4 py-3.5">Price</th>
              <th className="px-4 py-3.5">Variants</th>
              <th className="px-4 py-3.5">Stock</th>
              <th className="px-4 py-3.5">Status</th>
              <th className="px-4 py-3.5 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-hairline">
            {loading ? (
              <tr>
                <td colSpan={7} className="px-4 py-12 text-center text-stone">
                  Loading products...
                </td>
              </tr>
            ) : !data || data.items.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-12 text-center text-stone">
                  No products found matching your filters.
                </td>
              </tr>
            ) : (
              data.items.map((item) => (
                <tr key={item.id} className="hover:bg-alabaster/50">
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-3">
                      <div className="relative h-12 w-10 shrink-0 overflow-hidden bg-[#EFEFEB]">
                        {item.primary_image_url ? (
                          <Image
                            src={item.primary_image_url}
                            alt={item.name}
                            fill
                            sizes="40px"
                            className="object-cover"
                          />
                        ) : null}
                      </div>
                      <div>
                        <Link
                          href={`/admin/products/${item.id}`}
                          className="font-medium text-obsidian hover:underline"
                        >
                          {item.name}
                        </Link>
                        <p className="text-[11px] text-stone">
                          {item.sku_prefix ?? "No SKU"} · {item.slug}
                        </p>
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-3 text-charcoal">{item.category_name}</td>
                  <td className="px-4 py-3">
                    <p className="font-medium text-obsidian">
                      {formatMoney(item.base_price_minor, item.currency)}
                    </p>
                    {item.compare_at_price_minor ? (
                      <p className="text-[10px] text-stone line-through">
                        {formatMoney(item.compare_at_price_minor, item.currency)}
                      </p>
                    ) : null}
                  </td>
                  <td className="px-4 py-3 text-charcoal">{item.variant_count}</td>
                  <td className="px-4 py-3">
                    <span className={item.total_stock === 0 ? "text-destructive" : "text-obsidian"}>
                      {item.total_stock}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <Badge variant={item.status === "active" ? "default" : "outline"}>
                      {item.status}
                    </Badge>
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex justify-end gap-2">
                      {item.status === "active" ? (
                        <Link
                          href={`/products/${item.slug}`}
                          target="_blank"
                          title="View storefront page"
                          className="inline-flex h-8 w-8 items-center justify-center border border-hairline text-obsidian hover:border-obsidian"
                        >
                          <ExternalLink className="h-3.5 w-3.5" />
                        </Link>
                      ) : null}
                      <Link
                        href={`/admin/products/${item.id}`}
                        title="Edit product"
                        className="inline-flex h-8 w-8 items-center justify-center border border-hairline text-obsidian hover:border-obsidian"
                      >
                        <Edit className="h-3.5 w-3.5" />
                      </Link>
                      {item.status !== "archived" ? (
                        <button
                          type="button"
                          disabled={busyId === item.id}
                          onClick={() => void handleArchive(item.id, item.name)}
                          title="Archive product"
                          className="inline-flex h-8 w-8 items-center justify-center border border-hairline text-stone hover:border-destructive hover:text-destructive disabled:opacity-40"
                        >
                          <Archive className="h-3.5 w-3.5" />
                        </button>
                      ) : null}
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {data && data.meta.total_pages > 1 ? (
        <div className="flex items-center justify-between text-xs text-stone">
          <span>
            Page {data.meta.page} of {data.meta.total_pages} ({data.meta.total_items} total)
          </span>
          <div className="flex gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
            >
              Prev
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={page >= data.meta.total_pages}
              onClick={() => setPage((p) => p + 1)}
            >
              Next
            </Button>
          </div>
        </div>
      ) : null}
    </div>
  );
}

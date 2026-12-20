"use client";

import { useCallback, useEffect, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { AlertCircle, CheckCircle2, Star, Trash2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import type { CustomerReview, CustomerReviewList } from "@/types/account";

export default function MyReviewsPage() {
  const [reviews, setReviews] = useState<CustomerReview[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<CustomerReviewList>("/account/reviews");
      setReviews(data.items);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not load your reviews.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleDelete = async (id: string) => {
    if (!window.confirm("Delete this review permanently?")) return;
    setDeletingId(id);
    setError(null);
    try {
      await apiFetch(`/account/reviews/${id}`, { method: "DELETE" });
      setReviews((prev) => prev.filter((r) => r.id !== id));
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not delete review.");
    } finally {
      setDeletingId(null);
    }
  };

  if (loading) {
    return <div className="h-64 animate-pulse bg-neutral-200" />;
  }

  return (
    <div className="space-y-6">
      <div className="border border-hairline bg-white p-6">
        <h2 className="font-display text-3xl font-normal text-obsidian">
          My Reviews ({reviews.length})
        </h2>
        <p className="mt-1 text-sm text-stone">
          Manage your submitted reviews and track verified-purchase status.
        </p>
      </div>

      {error ? (
        <div className="flex items-center gap-2 border border-destructive/40 bg-white px-4 py-3 text-xs text-destructive">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {error}
        </div>
      ) : null}

      {reviews.length === 0 ? (
        <div className="border border-hairline bg-white p-12 text-center">
          <Star className="mx-auto mb-3 h-8 w-8 text-stone" strokeWidth={1.3} />
          <p className="font-display text-2xl text-obsidian">No reviews submitted yet</p>
          <p className="mt-2 text-sm text-stone">
            Open any product page to share your fit and fabric feedback.
          </p>
          <Link href="/categories" className="mt-5 inline-block">
            <Button variant="outline">Shop Collection</Button>
          </Link>
        </div>
      ) : (
        <ul className="space-y-4">
          {reviews.map((rev) => (
            <li
              key={rev.id}
              className="flex flex-col gap-4 border border-hairline bg-white p-5 sm:flex-row"
            >
              <Link
                href={`/products/${rev.product_slug}`}
                className="relative h-24 w-20 shrink-0 overflow-hidden bg-[#EFEFEB]"
              >
                {rev.product_image_url ? (
                  <Image
                    src={rev.product_image_url}
                    alt={rev.product_name}
                    fill
                    sizes="80px"
                    className="object-cover"
                  />
                ) : null}
              </Link>
              <div className="flex-1 space-y-1.5 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <Link
                    href={`/products/${rev.product_slug}`}
                    className="text-sm font-medium text-obsidian hover:underline"
                  >
                    {rev.product_name}
                  </Link>
                  <div className="flex items-center gap-2">
                    <Badge variant="outline">{rev.status}</Badge>
                    {rev.is_verified_purchase ? (
                      <span className="inline-flex items-center gap-1 text-[10px] uppercase tracking-nav text-obsidian">
                        <CheckCircle2 className="h-3 w-3" />
                        Verified Purchase
                      </span>
                    ) : null}
                  </div>
                </div>
                <div className="flex items-center gap-0.5 text-obsidian">
                  {Array.from({ length: 5 }).map((_, i) => (
                    <Star
                      key={i}
                      className={`h-3.5 w-3.5 ${
                        i < rev.rating ? "fill-obsidian text-obsidian" : "text-neutral-300"
                      }`}
                    />
                  ))}
                </div>
                {rev.title ? <p className="font-medium text-obsidian">{rev.title}</p> : null}
                {rev.body ? <p className="text-stone">{rev.body}</p> : null}
                <div className="flex items-center justify-between pt-2">
                  <span className="text-[10px] text-stone">
                    {new Date(rev.created_at).toLocaleDateString("en-IN")}
                  </span>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={deletingId === rev.id}
                    onClick={() => void handleDelete(rev.id)}
                    className="gap-1 text-destructive hover:border-destructive"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    Delete
                  </Button>
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

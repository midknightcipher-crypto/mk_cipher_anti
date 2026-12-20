"use client";

import { ChangeEvent, FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { AlertCircle, RotateCcw, Upload } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import type {
  EligibleReturnOrder,
  ReturnPolicy,
  ReturnRequestItem,
  ReturnRequestList,
} from "@/types/account";

export default function ReturnRequestsPage() {
  const [policy, setPolicy] = useState<ReturnPolicy | null>(null);
  const [eligibleOrders, setEligibleOrders] = useState<EligibleReturnOrder[]>([]);
  const [returns, setReturns] = useState<ReturnRequestItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const [selectedOrderNum, setSelectedOrderNum] = useState("");
  const [selectedItemId, setSelectedItemId] = useState("");
  const [quantity, setQuantity] = useState(1);
  const [requestType, setRequestType] = useState<"return" | "exchange">("return");
  const [exchangeVariantId, setExchangeVariantId] = useState("");
  const [reason, setReason] = useState("");
  const [notes, setNotes] = useState("");
  const [imageUrls, setImageUrls] = useState<string[]>([]);
  const [uploading, setUploading] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [pol, elig, retList] = await Promise.all([
        apiFetch<ReturnPolicy>("/account/returns/policy"),
        apiFetch<EligibleReturnOrder[]>("/account/returns/eligible-orders"),
        apiFetch<ReturnRequestList>("/account/returns"),
      ]);
      setPolicy(pol);
      setEligibleOrders(elig);
      setReturns(retList.items);
      if (pol.allowed_reasons[0] && !reason) {
        setReason(pol.allowed_reasons[0]);
      }
      const firstOrder = elig[0];
      if (firstOrder && !selectedOrderNum) {
        setSelectedOrderNum(firstOrder.order_number);
        const firstItem = firstOrder.items[0];
        if (firstItem) {
          setSelectedItemId(firstItem.order_item_id);
          setQuantity(1);
          setExchangeVariantId(firstItem.exchange_options[0]?.variant_id ?? "");
        }
      }
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not load returns data.");
    } finally {
      setLoading(false);
    }
  }, [reason, selectedOrderNum]);

  useEffect(() => {
    void load();
  }, [load]);

  const activeOrder = useMemo(
    () => eligibleOrders.find((o) => o.order_number === selectedOrderNum) ?? null,
    [eligibleOrders, selectedOrderNum],
  );
  const activeItem = useMemo(
    () => activeOrder?.items.find((i) => i.order_item_id === selectedItemId) ?? null,
    [activeOrder, selectedItemId],
  );

  const handleOrderChange = (orderNum: string) => {
    setSelectedOrderNum(orderNum);
    const ord = eligibleOrders.find((o) => o.order_number === orderNum);
    const firstItem = ord?.items[0];
    setSelectedItemId(firstItem?.order_item_id ?? "");
    setQuantity(1);
    setExchangeVariantId(firstItem?.exchange_options[0]?.variant_id ?? "");
  };

  const handleItemChange = (itemId: string) => {
    setSelectedItemId(itemId);
    const item = activeOrder?.items.find((i) => i.order_item_id === itemId);
    setQuantity(1);
    setExchangeVariantId(item?.exchange_options[0]?.variant_id ?? "");
  };

  const handleImageUpload = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setError(null);
    const form = new FormData();
    form.append("file", file);
    try {
      const apiBase = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";
      const resp = await fetch(`${apiBase}/account/returns/upload-image`, {
        method: "POST",
        credentials: "include",
        body: form,
      });
      if (!resp.ok) {
        const body = (await resp.json().catch(() => null)) as { error?: { message?: string } } | null;
        throw new Error(body?.error?.message || "Image upload unavailable.");
      }
      const data = (await resp.json()) as { secure_url: string };
      setImageUrls((prev) => [...prev, data.secure_url]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not upload image.");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedOrderNum || !reason.trim()) return;
    setSubmitting(true);
    setError(null);
    setSuccess(null);
    try {
      const payload: Record<string, unknown> = {
        order_number: selectedOrderNum,
        request_type: requestType,
        reason: reason.trim(),
        customer_notes: notes.trim() || null,
        supporting_image_urls: imageUrls,
      };
      if (activeItem) {
        payload.items = [{ order_item_id: activeItem.order_item_id, quantity }];
      }
      if (requestType === "exchange" && exchangeVariantId) {
        payload.exchange_variant_id = exchangeVariantId;
      }
      const created = await apiFetch<ReturnRequestItem>("/account/returns", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setSuccess(
        `${created.request_type === "exchange" ? "Exchange" : "Return"} request #${created.return_number} submitted for review. Refunds are never issued automatically.`,
      );
      setNotes("");
      setImageUrls([]);
      setSelectedOrderNum("");
      await load();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not submit request.");
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return <div className="h-64 animate-pulse bg-neutral-200" />;
  }

  return (
    <div className="space-y-6">
      <div className="border border-hairline bg-white p-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-display text-3xl font-normal text-obsidian">
              Returns &amp; Exchanges
            </h2>
            <p className="mt-1 text-sm text-stone">
              {policy
                ? `Policy: ${policy.return_window_days}-day window${policy.exchange_enabled ? " · Exchanges enabled" : ""}.`
                : "Submit a return or exchange for eligible delivered orders."}
            </p>
          </div>
          <Link href="/faq" className="text-xs uppercase tracking-nav text-obsidian underline">
            Return Policy FAQ
          </Link>
        </div>

        {eligibleOrders.length === 0 ? (
          <div className="mt-6 border border-hairline bg-alabaster/40 p-5 text-xs text-stone">
            No orders are currently eligible for a new return or exchange under store policy.
          </div>
        ) : (
          <form
            onSubmit={handleSubmit}
            className="mt-6 grid gap-4 border-t border-hairline pt-5 sm:grid-cols-2"
          >
            <div className="space-y-1.5">
              <Label htmlFor="ret-order">Eligible Order</Label>
              <select
                id="ret-order"
                value={selectedOrderNum}
                onChange={(e) => handleOrderChange(e.target.value)}
                className="flex h-10 w-full border border-input bg-white px-3 text-xs"
              >
                {eligibleOrders.map((ord) => (
                  <option key={ord.order_id} value={ord.order_number}>
                    #{ord.order_number}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="ret-type">Request Type</Label>
              <select
                id="ret-type"
                value={requestType}
                onChange={(e) => setRequestType(e.target.value as "return" | "exchange")}
                className="flex h-10 w-full border border-input bg-white px-3 text-xs"
              >
                <option value="return">Return for Refund</option>
                {policy?.exchange_enabled ? (
                  <option value="exchange">Exchange Size / Color</option>
                ) : null}
              </select>
            </div>

            {activeOrder && activeOrder.items.length > 0 ? (
              <>
                <div className="space-y-1.5">
                  <Label htmlFor="ret-item">Product</Label>
                  <select
                    id="ret-item"
                    value={selectedItemId}
                    onChange={(e) => handleItemChange(e.target.value)}
                    className="flex h-10 w-full border border-input bg-white px-3 text-xs"
                  >
                    {activeOrder.items.map((it) => (
                      <option key={it.order_item_id} value={it.order_item_id}>
                        {it.product_name} ({[it.color_name, it.size_code].filter(Boolean).join("/")}) — qty {it.quantity}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="ret-qty">Quantity</Label>
                  <Input
                    id="ret-qty"
                    type="number"
                    min={1}
                    max={activeItem?.quantity ?? 1}
                    value={quantity}
                    onChange={(e) => setQuantity(Math.max(1, Number(e.target.value) || 1))}
                  />
                </div>
              </>
            ) : null}

            {requestType === "exchange" && activeItem ? (
              <div className="space-y-1.5 sm:col-span-2">
                <Label htmlFor="ret-exch">Replacement Variant</Label>
                <select
                  id="ret-exch"
                  required
                  value={exchangeVariantId}
                  onChange={(e) => setExchangeVariantId(e.target.value)}
                  className="flex h-10 w-full border border-input bg-white px-3 text-xs"
                >
                  {activeItem.exchange_options.map((opt) => (
                    <option key={opt.variant_id} value={opt.variant_id}>
                      {opt.color_name} / {opt.size_code} ({opt.sku}) — {opt.available} in stock
                    </option>
                  ))}
                </select>
              </div>
            ) : null}

            <div className="space-y-1.5">
              <Label htmlFor="ret-reason">Reason</Label>
              <select
                id="ret-reason"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                className="flex h-10 w-full border border-input bg-white px-3 text-xs"
              >
                {(policy?.allowed_reasons ?? ["Size too small", "Damaged or defective"]).map((r) => (
                  <option key={r} value={r}>
                    {r}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="ret-img">Supporting Photo (Optional)</Label>
              <label className="flex h-10 cursor-pointer items-center gap-2 border border-dashed border-input px-3 text-xs text-stone hover:border-obsidian">
                <Upload className="h-3.5 w-3.5" />
                {uploading ? "Uploading..." : `Upload image (${imageUrls.length}/${policy?.max_supporting_images ?? 4})`}
                <input
                  id="ret-img"
                  type="file"
                  accept="image/*"
                  className="hidden"
                  disabled={uploading || imageUrls.length >= (policy?.max_supporting_images ?? 4)}
                  onChange={(e) => void handleImageUpload(e)}
                />
              </label>
            </div>

            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="ret-notes">Additional Notes (Optional)</Label>
              <Input
                id="ret-notes"
                placeholder="Unworn with original tags intact..."
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
              />
            </div>

            <div className="sm:col-span-2">
              <Button type="submit" disabled={submitting || !selectedOrderNum}>
                {submitting
                  ? "Submitting..."
                  : requestType === "exchange"
                    ? "Submit Exchange Request"
                    : "Submit Return Request"}
              </Button>
            </div>
          </form>
        )}
      </div>

      {error ? (
        <div className="flex items-center gap-2 border border-destructive/40 bg-white px-4 py-3 text-xs text-destructive">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {error}
        </div>
      ) : null}
      {success ? (
        <div className="border border-obsidian/30 bg-white px-4 py-3 text-xs text-obsidian">
          {success}
        </div>
      ) : null}

      {returns.length === 0 ? (
        <div className="border border-hairline bg-white p-12 text-center">
          <RotateCcw className="mx-auto mb-3 h-8 w-8 text-stone" strokeWidth={1.3} />
          <p className="font-display text-2xl text-obsidian">No return or exchange requests</p>
        </div>
      ) : (
        <ul className="space-y-4">
          {returns.map((ret) => (
            <li key={ret.id} className="border border-hairline bg-white p-5 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-hairline pb-3">
                <div>
                  <p className="font-medium text-obsidian">
                    #{ret.return_number}{" "}
                    <span className="uppercase text-stone">({ret.request_type ?? "return"})</span>
                  </p>
                  <Link
                    href={`/orders/${encodeURIComponent(ret.order_number)}`}
                    className="text-stone underline"
                  >
                    Order #{ret.order_number}
                  </Link>
                </div>
                <div className="flex gap-2">
                  <Badge variant="outline">
                    Inspection: {(ret.inspection_status ?? "pending").replace(/_/g, " ")}
                  </Badge>
                  <Badge>{ret.status.replace(/_/g, " ")}</Badge>
                </div>
              </div>
              <p className="mt-3 text-obsidian">
                <strong>Reason:</strong> {ret.reason}
              </p>
              {ret.customer_notes ? <p className="mt-1 text-stone">{ret.customer_notes}</p> : null}
              {ret.admin_notes ? (
                <p className="mt-2 border-l-2 border-obsidian pl-3 text-obsidian">
                  Studio note: {ret.admin_notes}
                </p>
              ) : null}
              {ret.items.length > 0 ? (
                <ul className="mt-3 space-y-1 text-stone">
                  {ret.items.map((it) => (
                    <li key={it.id}>
                      {it.product_name_snapshot ?? it.sku_snapshot} × {it.quantity}
                    </li>
                  ))}
                </ul>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

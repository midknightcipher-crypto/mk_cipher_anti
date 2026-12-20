"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { AlertCircle, Plus, Truck } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import type { ShipmentDetail, ShipmentListResponse, ShippingConfig } from "@/types/shipping";

export default function AdminShipmentsPage() {
  const [shipments, setShipments] = useState<ShipmentDetail[]>([]);
  const [config, setConfig] = useState<ShippingConfig | null>(null);
  const [statusFilter, setStatusFilter] = useState("");
  const [orderSearch, setOrderSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [newOrderNum, setNewOrderNum] = useState("");
  const [weightGrams, setWeightGrams] = useState("500");
  const [creating, setCreating] = useState(false);
  const [createMsg, setCreateMsg] = useState<string | null>(null);

  const loadShipments = useCallback(async () => {
    setLoading(true);
    setError(null);
    const params = new URLSearchParams();
    if (statusFilter) params.set("status", statusFilter);
    if (orderSearch.trim()) params.set("order_number", orderSearch.trim());
    const qs = params.toString() ? `?${params.toString()}` : "";
    try {
      const [list, cfg] = await Promise.all([
        apiFetch<ShipmentListResponse>(`/admin/shipments${qs}`),
        apiFetch<ShippingConfig>("/shipping/config", { skipAuthRefresh: true }),
      ]);
      setShipments(list.items);
      setConfig(cfg);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not load shipments.");
    } finally {
      setLoading(false);
    }
  }, [orderSearch, statusFilter]);

  useEffect(() => {
    void loadShipments();
  }, [loadShipments]);

  const handleCreateShipment = async (e: FormEvent) => {
    e.preventDefault();
    if (!newOrderNum.trim()) return;
    setCreating(true);
    setCreateMsg(null);
    setError(null);
    try {
      const created = await apiFetch<ShipmentDetail>("/admin/shipments", {
        method: "POST",
        body: JSON.stringify({
          order_number: newOrderNum.trim().toUpperCase(),
          weight_grams: Number(weightGrams) || 500,
        }),
      });
      setCreateMsg(
        `Shipment created for #${created.order_number} (SR ID: ${created.shiprocket_shipment_id}).`,
      );
      setNewOrderNum("");
      await loadShipments();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not create shipment.");
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="space-y-8">
      {/* Shiprocket Status */}
      <div className="flex flex-wrap items-center justify-between gap-4 border border-hairline bg-white px-5 py-4 text-xs">
        <div className="flex items-center gap-2">
          <Truck className="h-4 w-4 text-obsidian" />
          <span className="font-medium uppercase tracking-nav text-obsidian">
            Shiprocket Integration
          </span>
          <Badge variant={config?.configured ? "default" : "outline"}>
            {config?.configured ? "API Configured" : "Credentials Not Set"}
          </Badge>
          <Badge variant="outline">
            Webhook: {config?.webhook_configured ? "Protected" : "Unconfigured"}
          </Badge>
        </div>
        {config ? (
          <span className="text-stone">
            Pickup: {config.pickup_location} ({config.pickup_postcode})
          </span>
        ) : null}
      </div>

      {error ? (
        <div className="flex items-center gap-2 border border-destructive/40 bg-white px-4 py-3 text-xs text-destructive">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      ) : null}
      {createMsg ? (
        <div className="border border-obsidian/30 bg-white px-4 py-3 text-xs text-obsidian">
          {createMsg}
        </div>
      ) : null}

      {/* Create Forward Shipment */}
      <form
        onSubmit={handleCreateShipment}
        className="grid gap-4 border border-hairline bg-white p-6 sm:grid-cols-12 sm:items-end"
      >
        <div className="space-y-1.5 sm:col-span-5">
          <Label htmlFor="sr-order-num">Order Number</Label>
          <Input
            id="sr-order-num"
            required
            placeholder="MC-20261220-XXXXXX"
            value={newOrderNum}
            onChange={(e) => setNewOrderNum(e.target.value)}
          />
        </div>
        <div className="space-y-1.5 sm:col-span-3">
          <Label htmlFor="sr-weight">Weight (grams)</Label>
          <Input
            id="sr-weight"
            type="number"
            min={50}
            max={50000}
            value={weightGrams}
            onChange={(e) => setWeightGrams(e.target.value)}
          />
        </div>
        <div className="sm:col-span-4">
          <Button type="submit" disabled={creating} className="w-full gap-1.5">
            <Plus className="h-4 w-4" />
            {creating ? "Creating..." : "Create Shiprocket Shipment"}
          </Button>
        </div>
      </form>

      {/* Filter Bar */}
      <div className="flex flex-wrap items-center gap-3">
        <Input
          placeholder="Filter by order number..."
          value={orderSearch}
          onChange={(e) => setOrderSearch(e.target.value)}
          className="max-w-xs"
        />
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="h-10 border border-input bg-white px-3 text-xs"
        >
          <option value="">All Statuses</option>
          <option value="pending">Pending</option>
          <option value="ready_to_ship">Ready to Ship</option>
          <option value="label_generated">Label Generated</option>
          <option value="picked_up">Picked Up</option>
          <option value="in_transit">In Transit</option>
          <option value="out_for_delivery">Out for Delivery</option>
          <option value="delivered">Delivered</option>
          <option value="rto">RTO</option>
          <option value="cancelled">Cancelled</option>
        </select>
        <Button variant="outline" size="sm" onClick={() => void loadShipments()}>
          Refresh
        </Button>
      </div>

      {/* Shipments Table */}
      <div className="overflow-x-auto border border-hairline bg-white">
        {loading ? (
          <div className="p-8 text-xs text-stone">Loading shipments...</div>
        ) : shipments.length === 0 ? (
          <div className="p-10 text-center text-sm text-stone">
            No shipments found. Create one above for a confirmed order.
          </div>
        ) : (
          <table className="w-full text-left text-xs">
            <thead className="border-b border-hairline bg-alabaster text-[10px] uppercase tracking-nav text-stone">
              <tr>
                <th className="px-4 py-3">Order</th>
                <th className="px-4 py-3">Direction</th>
                <th className="px-4 py-3">Courier / AWB</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">NDR</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-hairline">
              {shipments.map((sh) => (
                <tr key={sh.id} className="hover:bg-alabaster/50">
                  <td className="px-4 py-3 font-medium text-obsidian">#{sh.order_number}</td>
                  <td className="px-4 py-3 uppercase text-stone">{sh.direction}</td>
                  <td className="px-4 py-3">
                    <p className="text-obsidian">{sh.courier_name ?? "Unassigned"}</p>
                    <p className="font-mono text-[10px] text-stone">{sh.awb_code ?? "No AWB"}</p>
                  </td>
                  <td className="px-4 py-3">
                    <Badge variant={sh.status === "delivered" ? "default" : "outline"}>
                      {sh.status.replace(/_/g, " ")}
                    </Badge>
                  </td>
                  <td className="px-4 py-3 text-destructive">{sh.ndr_reason ?? "—"}</td>
                  <td className="px-4 py-3 text-right">
                    <Link
                      href={`/admin/shipments/${sh.id}`}
                      className="text-xs font-medium uppercase tracking-nav text-obsidian underline underline-offset-4"
                    >
                      Manage
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

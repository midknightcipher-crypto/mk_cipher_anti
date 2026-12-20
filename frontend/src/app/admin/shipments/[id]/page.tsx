"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  Download,
  RefreshCw,
  RotateCcw,
  Truck,
  XCircle,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import type { ShipmentDetail } from "@/types/shipping";

export default function AdminShipmentDetailPage() {
  const { id } = useParams<{ id: string }>();

  const [shipment, setShipment] = useState<ShipmentDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const [courierId, setCourierId] = useState("");
  const [ndrReason, setNdrReason] = useState("");
  const [returnReason, setReturnReason] = useState("");

  const loadDetail = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<ShipmentDetail>(`/admin/shipments/${id}`);
      setShipment(data);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not load shipment.");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    void loadDetail();
  }, [loadDetail]);

  const runAction = async (path: string, body?: Record<string, unknown>, successMsg?: string) => {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const updated = await apiFetch<ShipmentDetail>(path, {
        method: "POST",
        body: body ? JSON.stringify(body) : JSON.stringify({}),
      });
      setShipment(updated);
      if (successMsg) setMessage(successMsg);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Action failed.");
    } finally {
      setBusy(false);
    }
  };

  if (loading) {
    return <div className="h-72 animate-pulse bg-neutral-200" />;
  }

  if (!shipment) {
    return (
      <div className="border border-hairline bg-white p-10 text-center">
        <p className="text-sm text-destructive">{error ?? "Shipment not found."}</p>
        <Link href="/admin/shipments" className="mt-4 inline-block">
          <Button variant="outline">Back to Shipments</Button>
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      <Link
        href="/admin/shipments"
        className="inline-flex items-center gap-1.5 text-[11px] uppercase tracking-nav text-stone hover:text-obsidian"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        All Shipments
      </Link>

      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-hairline pb-5">
        <div>
          <p className="text-[11px] uppercase tracking-nav text-stone">
            {shipment.direction} shipment · Order #{shipment.order_number}
          </p>
          <h2 className="mt-1 font-display text-3xl text-obsidian">
            {shipment.awb_code ? `AWB ${shipment.awb_code}` : `SR #${shipment.shiprocket_shipment_id}`}
          </h2>
          <p className="mt-1 text-xs text-stone">
            Courier: {shipment.courier_name ?? "Not assigned yet"} · Weight:{" "}
            {shipment.weight_grams ?? "—"} g
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant={shipment.status === "delivered" ? "default" : "outline"}>
            {shipment.status.replace(/_/g, " ")}
          </Badge>
          {shipment.label_url ? (
            <a href={shipment.label_url} target="_blank" rel="noreferrer">
              <Button variant="outline" size="sm" className="gap-1.5">
                <Download className="h-3.5 w-3.5" />
                Download Label
              </Button>
            </a>
          ) : null}
        </div>
      </div>

      {error ? (
        <div className="flex items-center gap-2 border border-destructive/40 bg-white px-4 py-3 text-xs text-destructive">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      ) : null}
      {message ? (
        <div className="border border-obsidian/30 bg-white px-4 py-3 text-xs text-obsidian">
          {message}
        </div>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Operations */}
        <div className="space-y-5 lg:col-span-5">
          <section className="space-y-3 border border-hairline bg-white p-5">
            <h3 className="border-b border-hairline pb-2 text-xs font-medium uppercase tracking-nav text-obsidian">
              Courier &amp; AWB Assignment
            </h3>
            <div className="flex gap-2">
              <Input
                placeholder="Courier ID (optional auto-assign)"
                value={courierId}
                onChange={(e) => setCourierId(e.target.value)}
                disabled={Boolean(shipment.awb_code)}
              />
              <Button
                disabled={busy || Boolean(shipment.awb_code)}
                onClick={() =>
                  void runAction(
                    `/admin/shipments/${shipment.id}/awb`,
                    courierId.trim() ? { courier_id: Number(courierId) } : {},
                    "Courier assigned & AWB generated.",
                  )
                }
              >
                Assign AWB
              </Button>
            </div>
            <div className="flex flex-wrap gap-2 pt-1">
              <Button
                variant="outline"
                size="sm"
                disabled={busy}
                onClick={() =>
                  void runAction(
                    `/admin/shipments/${shipment.id}/label`,
                    {},
                    "Shipping label URL generated.",
                  )
                }
              >
                Generate Label
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={busy || !shipment.awb_code}
                onClick={() =>
                  void runAction(
                    `/admin/shipments/${shipment.id}/pickup`,
                    {},
                    "Courier pickup requested.",
                  )
                }
                className="gap-1.5"
              >
                <Truck className="h-3.5 w-3.5" />
                Request Pickup
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={busy}
                onClick={() =>
                  void runAction(
                    `/admin/shipments/${shipment.id}/track`,
                    {},
                    "Tracking synced from Shiprocket.",
                  )
                }
                className="gap-1.5"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Sync Tracking
              </Button>
            </div>
          </section>

          <section className="space-y-3 border border-hairline bg-white p-5">
            <h3 className="border-b border-hairline pb-2 text-xs font-medium uppercase tracking-nav text-obsidian">
              Failed Delivery (NDR) / Cancel
            </h3>
            <div className="space-y-2">
              <Label>Record Failed Delivery Reason</Label>
              <div className="flex gap-2">
                <Input
                  placeholder="Customer unavailable / address issue"
                  value={ndrReason}
                  onChange={(e) => setNdrReason(e.target.value)}
                />
                <Button
                  variant="outline"
                  size="sm"
                  disabled={busy || ndrReason.trim().length < 3}
                  onClick={() =>
                    void runAction(
                      `/admin/shipments/${shipment.id}/failed-delivery`,
                      { reason: ndrReason.trim() },
                      "Failed delivery attempt logged.",
                    )
                  }
                >
                  Log NDR
                </Button>
              </div>
            </div>
            <Button
              variant="outline"
              size="sm"
              disabled={busy || shipment.status === "cancelled" || shipment.status === "delivered"}
              onClick={() =>
                void runAction(
                  `/admin/shipments/${shipment.id}/cancel`,
                  { reason: "Cancelled from admin console." },
                  "Shipment cancelled.",
                )
              }
              className="gap-1.5 text-destructive hover:border-destructive"
            >
              <XCircle className="h-3.5 w-3.5" />
              Cancel Shipment
            </Button>
          </section>

          {shipment.status === "delivered" && shipment.direction === "forward" ? (
            <section className="space-y-3 border border-hairline bg-white p-5">
              <h3 className="border-b border-hairline pb-2 text-xs font-medium uppercase tracking-nav text-obsidian">
                Initiate Return Shipment
              </h3>
              <div className="flex gap-2">
                <Input
                  placeholder="Size exchange / defect reason"
                  value={returnReason}
                  onChange={(e) => setReturnReason(e.target.value)}
                />
                <Button
                  variant="outline"
                  size="sm"
                  disabled={busy || returnReason.trim().length < 3}
                  onClick={() =>
                    void runAction(
                      "/admin/shipments/returns",
                      { order_number: shipment.order_number, reason: returnReason.trim() },
                      "Return shipment initiated in Shiprocket.",
                    )
                  }
                  className="gap-1.5"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  Create Return
                </Button>
              </div>
            </section>
          ) : null}
        </div>

        {/* Tracking Timeline */}
        <section className="border border-hairline bg-white p-6 lg:col-span-7">
          <h3 className="mb-4 border-b border-hairline pb-3 text-xs font-medium uppercase tracking-nav text-obsidian">
            Tracking Timeline ({shipment.tracking_events.length})
          </h3>
          {shipment.tracking_events.length === 0 ? (
            <p className="text-xs text-stone">No tracking scans recorded yet.</p>
          ) : (
            <ol className="space-y-4 border-l border-hairline pl-5">
              {shipment.tracking_events.map((ev) => (
                <li key={ev.id} className="relative">
                  <span className="absolute -left-[25px] top-1 h-2.5 w-2.5 rounded-full bg-obsidian" />
                  <p className="text-xs font-medium text-obsidian">{ev.status_label}</p>
                  {ev.description ? <p className="text-xs text-stone">{ev.description}</p> : null}
                  <p className="text-[10px] text-stone">
                    {new Date(ev.event_timestamp).toLocaleString("en-IN")}
                    {ev.location ? ` · ${ev.location}` : ""}
                  </p>
                </li>
              ))}
            </ol>
          )}
        </section>
      </div>
    </div>
  );
}

"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { AlertCircle, Bell, CheckCheck } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import type { NotificationItem, NotificationList } from "@/types/account";

export default function NotificationsPage() {
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const qs = unreadOnly ? "?unread_only=true" : "";
      const data = await apiFetch<NotificationList>(`/account/notifications${qs}`);
      setItems(data.items);
      setUnreadCount(data.unread_count);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not load notifications.");
    } finally {
      setLoading(false);
    }
  }, [unreadOnly]);

  useEffect(() => {
    void load();
  }, [load]);

  const toggleRead = async (item: NotificationItem) => {
    setBusyId(item.id);
    setError(null);
    try {
      const updated = await apiFetch<NotificationItem>(`/account/notifications/${item.id}/read`, {
        method: "PATCH",
        body: JSON.stringify({ is_read: !item.is_read }),
      });
      setItems((prev) =>
        unreadOnly && updated.is_read
          ? prev.filter((n) => n.id !== updated.id)
          : prev.map((n) => (n.id === updated.id ? updated : n)),
      );
      setUnreadCount((c) => Math.max(0, c + (updated.is_read ? -1 : 1)));
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not update notification.");
    } finally {
      setBusyId(null);
    }
  };

  const markAllRead = async () => {
    setError(null);
    try {
      await apiFetch("/account/notifications/read-all", { method: "POST" });
      await load();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not mark all read.");
    }
  };

  if (loading) {
    return <div className="h-64 animate-pulse bg-neutral-200" />;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border border-hairline bg-white p-6">
        <div>
          <h2 className="font-display text-3xl font-normal text-obsidian">
            Notifications {unreadCount > 0 ? `(${unreadCount} unread)` : ""}
          </h2>
          <p className="mt-1 text-sm text-stone">
            Order updates, return status alerts, and account notifications.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            variant={unreadOnly ? "default" : "outline"}
            size="sm"
            onClick={() => setUnreadOnly((v) => !v)}
          >
            {unreadOnly ? "Showing Unread" : "Filter Unread"}
          </Button>
          {unreadCount > 0 ? (
            <Button variant="outline" size="sm" onClick={() => void markAllRead()} className="gap-1.5">
              <CheckCheck className="h-3.5 w-3.5" />
              Mark All Read
            </Button>
          ) : null}
        </div>
      </div>

      {error ? (
        <div className="flex items-center gap-2 border border-destructive/40 bg-white px-4 py-3 text-xs text-destructive">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {error}
        </div>
      ) : null}

      {items.length === 0 ? (
        <div className="border border-hairline bg-white p-12 text-center">
          <Bell className="mx-auto mb-3 h-8 w-8 text-stone" strokeWidth={1.3} />
          <p className="font-display text-2xl text-obsidian">
            {unreadOnly ? "No unread notifications" : "No notifications yet"}
          </p>
          <p className="mt-2 text-sm text-stone">
            You will receive updates here when orders, shipments, or returns change status.
          </p>
        </div>
      ) : (
        <ul className="space-y-3">
          {items.map((item) => (
            <li
              key={item.id}
              className={`border p-5 transition-colors ${
                item.is_read ? "border-hairline bg-white" : "border-obsidian bg-alabaster/40"
              }`}
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="space-y-1 text-xs">
                  <div className="flex items-center gap-2">
                    <p className="text-sm font-medium text-obsidian">{item.title}</p>
                    {!item.is_read ? <Badge>Unread</Badge> : null}
                  </div>
                  <p className="text-stone">{item.message}</p>
                  <p className="text-[10px] text-stone">
                    {new Date(item.created_at).toLocaleString("en-IN")}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  {item.action_url ? (
                    <Link
                      href={item.action_url}
                      className="text-[11px] uppercase tracking-nav text-obsidian underline"
                    >
                      View
                    </Link>
                  ) : null}
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={busyId === item.id}
                    onClick={() => void toggleRead(item)}
                  >
                    {item.is_read ? "Mark Unread" : "Mark Read"}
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

"use client";

import { useCallback, useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ApiClientError, apiFetch } from "@/lib/api-client";

interface ContactRow {
  id: string;
  name: string;
  email: string;
  subject: string;
  message: string;
  status: string;
  created_at: string;
}

interface SubRow {
  id: string;
  email: string;
  source: string;
  is_active: boolean;
  subscribed_at: string;
}

export default function AdminSupportPage() {
  const [messages, setMessages] = useState<ContactRow[]>([]);
  const [subs, setSubs] = useState<SubRow[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [m, n] = await Promise.all([
        apiFetch<{ items: ContactRow[] }>("/admin/contact-messages"),
        apiFetch<{ items: SubRow[] }>("/admin/newsletter"),
      ]);
      setMessages(m.items);
      setSubs(n.items);
    } catch (e) {
      setError(e instanceof ApiClientError ? e.message : "Failed to load support data.");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const setMsgStatus = async (id: string, status: "in_progress" | "resolved" | "spam") => {
    setError(null);
    setMsg(null);
    setBusyId(id);
    try {
      await apiFetch(`/admin/contact-messages/${id}`, { method: "PATCH", body: JSON.stringify({ status }) });
      setMsg(`Message marked ${status.replace(/_/g, " ")}.`);
      await load();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not update message status.");
    } finally {
      setBusyId(null);
    }
  };

  const toggleSub = async (s: SubRow) => {
    setError(null);
    setMsg(null);
    setBusyId(s.id);
    try {
      await apiFetch(`/admin/newsletter/${s.id}`, { method: "PATCH", body: JSON.stringify({ is_active: !s.is_active }) });
      setMsg(`${s.email} ${s.is_active ? "unsubscribed" : "reactivated"}.`);
      await load();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not update subscriber.");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-8">
      <h2 className="font-display text-3xl text-obsidian">Support Messages &amp; Newsletter</h2>
      {msg ? <p className="border border-obsidian/30 bg-white p-3 text-xs text-obsidian">{msg}</p> : null}
      {error ? <p className="border border-destructive/40 bg-white p-3 text-xs text-destructive">{error}</p> : null}

      <section className="space-y-3 border border-hairline bg-white p-5">
        <h3 className="text-xs font-medium uppercase tracking-nav text-obsidian">Contact Messages ({messages.length})</h3>
        {messages.length === 0 ? <p className="text-xs text-stone">No contact messages yet.</p> : (
          <ul className="divide-y divide-hairline text-xs">
            {messages.map((m) => (
              <li key={m.id} className="space-y-2 py-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-medium text-obsidian">{m.subject} — {m.name} ({m.email})</p>
                  <Badge variant="outline">{m.status}</Badge>
                </div>
                <p className="text-stone">{m.message}</p>
                <div className="flex gap-2">
                  <Button size="sm" variant="outline" disabled={busyId === m.id} onClick={() => void setMsgStatus(m.id, "in_progress")}>In Progress</Button>
                  <Button size="sm" disabled={busyId === m.id} onClick={() => void setMsgStatus(m.id, "resolved")}>Resolve</Button>
                  <Button size="sm" variant="outline" disabled={busyId === m.id} onClick={() => void setMsgStatus(m.id, "spam")}>Spam</Button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="border border-hairline bg-white p-5">
        <h3 className="mb-3 text-xs font-medium uppercase tracking-nav text-obsidian">Newsletter Subscribers ({subs.length})</h3>
        <ul className="divide-y divide-hairline text-xs">
          {subs.map((s) => (
            <li key={s.id} className="flex items-center justify-between py-2">
              <span>{s.email} <span className="text-stone">({s.source})</span></span>
              <Button size="sm" variant="outline" disabled={busyId === s.id} onClick={() => void toggleSub(s)}>
                {s.is_active ? "Unsubscribe" : "Reactivate"}
              </Button>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

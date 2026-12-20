"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError, apiFetch } from "@/lib/api-client";

interface BannerRow {
  id: string;
  title: string;
  subtitle: string | null;
  cta_url: string | null;
  placement: string;
  is_active: boolean;
}

interface SectionRow {
  id: string;
  section_key: string;
  section_type: string;
  title: string | null;
  sort_order: number;
  is_active: boolean;
}

interface SettingRow {
  id: string;
  setting_key: string;
  group_name: string;
  value_json: Record<string, unknown>;
}

export default function AdminContentPage() {
  const [banners, setBanners] = useState<BannerRow[]>([]);
  const [sections, setSections] = useState<SectionRow[]>([]);
  const [settings, setSettings] = useState<SettingRow[]>([]);
  const [title, setTitle] = useState("");
  const [ctaUrl, setCtaUrl] = useState("/categories");
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    const errors: string[] = [];
    const [b, s, st] = await Promise.all([
      apiFetch<{ items: BannerRow[] }>("/admin/banners").catch((e) => {
        errors.push(e instanceof ApiClientError ? e.message : "Failed to load banners.");
        return { items: [] };
      }),
      apiFetch<SectionRow[]>("/admin/homepage/sections").catch((e) => {
        errors.push(e instanceof ApiClientError ? e.message : "Failed to load sections.");
        return [];
      }),
      apiFetch<SettingRow[]>("/admin/settings").catch((e) => {
        errors.push(e instanceof ApiClientError ? e.message : "Failed to load settings.");
        return [];
      }),
    ]);
    setBanners(b.items);
    setSections(s);
    setSettings(st);
    if (errors.length > 0) setError(errors[0] ?? "Failed to load content.");
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const addBanner = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setMsg(null);
    try {
      await apiFetch("/admin/banners", {
        method: "POST",
        body: JSON.stringify({ title: title.trim(), cta_url: ctaUrl.trim(), placement: "mid_page" }),
      });
      setTitle("");
      setMsg("Banner created.");
      await load();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to create banner.");
    }
  };

  const toggleSection = async (sec: SectionRow) => {
    setError(null);
    setMsg(null);
    setBusyId(sec.id);
    try {
      await apiFetch(`/admin/homepage/sections/${sec.id}`, {
        method: "PATCH",
        body: JSON.stringify({ is_active: !sec.is_active }),
      });
      setMsg(`Section "${sec.title || sec.section_key}" ${sec.is_active ? "hidden" : "shown"}.`);
      await load();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to update section.");
    } finally {
      setBusyId(null);
    }
  };

  const deleteBanner = async (id: string) => {
    setError(null);
    setMsg(null);
    setBusyId(id);
    try {
      await apiFetch(`/admin/banners/${id}`, { method: "DELETE" });
      setMsg("Banner deleted.");
      await load();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to delete banner.");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-8">
      <h2 className="font-display text-3xl text-obsidian">Banners, Homepage &amp; Settings</h2>
      {msg ? <p className="border border-obsidian/30 bg-white p-3 text-xs text-obsidian">{msg}</p> : null}
      {error ? <p className="border border-destructive/40 bg-white p-3 text-xs text-destructive">{error}</p> : null}

      <section className="space-y-4 border border-hairline bg-white p-5">
        <h3 className="text-xs font-medium uppercase tracking-nav text-obsidian">Banners</h3>
        <form onSubmit={addBanner} className="grid gap-3 sm:grid-cols-12 sm:items-end">
          <div className="sm:col-span-5">
            <Label>Banner Title</Label>
            <Input required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Autumn Drop" />
          </div>
          <div className="sm:col-span-5">
            <Label>CTA URL</Label>
            <Input value={ctaUrl} onChange={(e) => setCtaUrl(e.target.value)} />
          </div>
          <Button type="submit" className="sm:col-span-2">Add Banner</Button>
        </form>
        <ul className="divide-y divide-hairline text-xs">
          {banners.map((b) => (
            <li key={b.id} className="flex items-center justify-between py-2.5">
              <span><strong>{b.title}</strong> ({b.placement}) → {b.cta_url ?? "—"}</span>
              <Button variant="outline" size="sm" disabled={busyId === b.id} onClick={() => void deleteBanner(b.id)} className="text-destructive">Delete</Button>
            </li>
          ))}
        </ul>
      </section>

      <section className="border border-hairline bg-white p-5">
        <h3 className="mb-3 text-xs font-medium uppercase tracking-nav text-obsidian">Homepage Sections</h3>
        <ul className="divide-y divide-hairline text-xs">
          {sections.map((sec) => (
            <li key={sec.id} className="flex items-center justify-between py-2.5">
              <div>
                <p className="font-medium text-obsidian">{sec.title || sec.section_key}</p>
                <p className="font-mono text-[10px] text-stone">{sec.section_type} · order {sec.sort_order}</p>
              </div>
              <Button variant="outline" size="sm" disabled={busyId === sec.id} onClick={() => void toggleSection(sec)}>
                {sec.is_active ? "Hide" : "Show"}
              </Button>
            </li>
          ))}
        </ul>
      </section>

      <section className="border border-hairline bg-white p-5">
        <h3 className="mb-3 text-xs font-medium uppercase tracking-nav text-obsidian">Site Settings</h3>
        <ul className="space-y-3 text-xs">
          {settings.map((st) => (
            <li key={st.id} className="border border-hairline p-3">
              <div className="flex items-center justify-between">
                <span className="font-mono font-medium">{st.setting_key}</span>
                <Badge variant="outline">{st.group_name}</Badge>
              </div>
              <pre className="mt-2 overflow-x-auto bg-alabaster p-2 text-[10px]">
                {JSON.stringify(st.value_json, null, 2)}
              </pre>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

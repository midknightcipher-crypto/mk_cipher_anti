"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError, apiFetch } from "@/lib/api-client";

interface CollectionItem {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  is_featured: boolean;
  is_active: boolean;
  sort_order: number;
  product_count: number;
}

export default function AdminCollectionsPage() {
  const [items, setItems] = useState<CollectionItem[]>([]);
  const [search, setSearch] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [featured, setFeatured] = useState(false);

  const load = useCallback(async () => {
    setError(null);
    const qs = search.trim() ? `?search=${encodeURIComponent(search.trim())}` : "";
    try {
      const res = await apiFetch<{ items: CollectionItem[] }>(`/admin/collections${qs}`);
      setItems(res.items);
    } catch (e) {
      setError(e instanceof ApiClientError ? e.message : "Failed to load collections.");
    }
  }, [search]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setMsg(null);
    try {
      await apiFetch("/admin/collections", {
        method: "POST",
        body: JSON.stringify({ name: name.trim(), slug: slug.trim().toLowerCase(), is_featured: featured }),
      });
      setName("");
      setSlug("");
      setFeatured(false);
      setMsg("Collection created.");
      await load();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to create collection.");
    }
  };

  const toggleActive = async (item: CollectionItem) => {
    setError(null);
    setMsg(null);
    setBusyId(item.id);
    try {
      await apiFetch(`/admin/collections/${item.id}`, {
        method: "PATCH",
        body: JSON.stringify({ is_active: !item.is_active }),
      });
      setMsg(`Collection "${item.name}" ${item.is_active ? "archived" : "activated"}.`);
      await load();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to update collection.");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-6">
      <h2 className="font-display text-3xl text-obsidian">Collections</h2>
      {msg ? <p className="border border-obsidian/30 bg-white p-3 text-xs text-obsidian">{msg}</p> : null}
      {error ? <p className="border border-destructive/40 bg-white p-3 text-xs text-destructive">{error}</p> : null}

      <form onSubmit={handleCreate} className="grid gap-3 border border-hairline bg-white p-5 sm:grid-cols-12 sm:items-end">
        <div className="sm:col-span-4">
          <Label>Name</Label>
          <Input required value={name} onChange={(e) => setName(e.target.value)} placeholder="Monochrome Edit" />
        </div>
        <div className="sm:col-span-4">
          <Label>Slug</Label>
          <Input required value={slug} onChange={(e) => setSlug(e.target.value)} placeholder="monochrome-edit" />
        </div>
        <label className="flex items-center gap-2 pb-2 text-xs sm:col-span-2">
          <input type="checkbox" checked={featured} onChange={(e) => setFeatured(e.target.checked)} />
          Featured
        </label>
        <Button type="submit" className="sm:col-span-2">Add Collection</Button>
      </form>

      <Input placeholder="Search collections..." value={search} onChange={(e) => setSearch(e.target.value)} className="max-w-xs" />

      <div className="overflow-x-auto border border-hairline bg-white">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-hairline bg-alabaster text-[10px] uppercase tracking-nav text-stone">
            <tr>
              <th className="px-4 py-3">Name</th>
              <th className="px-4 py-3">Slug</th>
              <th className="px-4 py-3">Products</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-hairline">
            {items.map((c) => (
              <tr key={c.id}>
                <td className="px-4 py-3 font-medium text-obsidian">{c.name}</td>
                <td className="px-4 py-3 font-mono text-stone">{c.slug}</td>
                <td className="px-4 py-3">{c.product_count}</td>
                <td className="px-4 py-3">
                  <Badge variant={c.is_active ? "default" : "outline"}>{c.is_active ? "Active" : "Archived"}</Badge>
                  {c.is_featured ? <Badge variant="outline" className="ml-1">Featured</Badge> : null}
                </td>
                <td className="px-4 py-3 text-right">
                  <Button variant="outline" size="sm" disabled={busyId === c.id} onClick={() => void toggleActive(c)}>
                    {c.is_active ? "Archive" : "Activate"}
                  </Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

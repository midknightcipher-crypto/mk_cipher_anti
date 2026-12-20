"use client";

import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import type { AdminCategory, AdminColor, AdminSize } from "@/types/admin-catalog";

export default function AdminTaxonomyPage() {
  const [categories, setCategories] = useState<AdminCategory[]>([]);
  const [sizes, setSizes] = useState<AdminSize[]>([]);
  const [colors, setColors] = useState<AdminColor[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const [catName, setCatName] = useState("");
  const [catSlug, setCatSlug] = useState("");
  const [catParentId, setCatParentId] = useState("");

  const [sizeCode, setSizeCode] = useState("");
  const [sizeName, setSizeName] = useState("");

  const [colorName, setColorName] = useState("");
  const [colorSlug, setColorSlug] = useState("");
  const [colorHex, setColorHex] = useState("#0A0A0A");

  const loadAll = useCallback(async () => {
    try {
      const [c, s, col] = await Promise.all([
        apiFetch<AdminCategory[]>("/admin/categories"),
        apiFetch<AdminSize[]>("/admin/sizes"),
        apiFetch<AdminColor[]>("/admin/colors"),
      ]);
      setCategories(c);
      setSizes(s);
      setColors(col);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not load taxonomy.");
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleAddCategory = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setMessage(null);
    try {
      await apiFetch("/admin/categories", {
        method: "POST",
        body: JSON.stringify({
          name: catName,
          slug: catSlug,
          parent_id: catParentId || null,
        }),
      });
      setCatName("");
      setCatSlug("");
      setMessage("Category created.");
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to add category.");
    }
  };

  const handleAddSize = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setMessage(null);
    try {
      await apiFetch("/admin/sizes", {
        method: "POST",
        body: JSON.stringify({ code: sizeCode, name: sizeName }),
      });
      setSizeCode("");
      setSizeName("");
      setMessage("Size created.");
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to add size.");
    }
  };

  const handleAddColor = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setMessage(null);
    try {
      await apiFetch("/admin/colors", {
        method: "POST",
        body: JSON.stringify({ name: colorName, slug: colorSlug, hex_code: colorHex }),
      });
      setColorName("");
      setColorSlug("");
      setMessage("Color created.");
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to add color.");
    }
  };

  const parentCats = categories.filter((c) => !c.parent_id && c.is_active);

  return (
    <div className="space-y-10">
      {message ? <div className="border border-obsidian bg-white px-4 py-3 text-xs">{message}</div> : null}
      {error ? <div className="border border-destructive/40 bg-white px-4 py-3 text-xs text-destructive">{error}</div> : null}

      <section className="space-y-5 border border-hairline bg-white p-6">
        <h2 className="text-xs font-medium uppercase tracking-nav text-obsidian">
          Categories &amp; Subcategories ({categories.filter((c) => c.is_active).length} active)
        </h2>
        <form onSubmit={handleAddCategory} className="grid gap-3 sm:grid-cols-4 sm:items-end">
          <div className="space-y-1">
            <Label>Name</Label>
            <Input value={catName} onChange={(e) => setCatName(e.target.value)} required />
          </div>
          <div className="space-y-1">
            <Label>Slug</Label>
            <Input value={catSlug} onChange={(e) => setCatSlug(e.target.value)} required />
          </div>
          <div className="space-y-1">
            <Label>Parent Category</Label>
            <select
              value={catParentId}
              onChange={(e) => setCatParentId(e.target.value)}
              className="flex h-10 w-full border border-input bg-white px-3 text-xs"
            >
              <option value="">None (Top-level)</option>
              {parentCats.map((pc) => (
                <option key={pc.id} value={pc.id}>
                  {pc.name}
                </option>
              ))}
            </select>
          </div>
          <Button type="submit">Add Category</Button>
        </form>
        <div className="flex flex-wrap gap-2">
          {categories
            .filter((c) => c.is_active)
            .map((c) => (
              <span key={c.id} className="border border-hairline bg-alabaster px-3 py-1 text-xs">
                {c.parent_id ? "↳ " : ""}
                {c.name} <span className="text-stone">({c.slug})</span>
              </span>
            ))}
        </div>
      </section>

      <div className="grid gap-8 lg:grid-cols-2">
        <section className="space-y-5 border border-hairline bg-white p-6">
          <h2 className="text-xs font-medium uppercase tracking-nav text-obsidian">
            Sizes ({sizes.length})
          </h2>
          <form onSubmit={handleAddSize} className="grid gap-3 sm:grid-cols-3 sm:items-end">
            <div className="space-y-1">
              <Label>Code</Label>
              <Input value={sizeCode} onChange={(e) => setSizeCode(e.target.value)} placeholder="32" required />
            </div>
            <div className="space-y-1">
              <Label>Label</Label>
              <Input value={sizeName} onChange={(e) => setSizeName(e.target.value)} placeholder="Waist 32" required />
            </div>
            <Button type="submit">Add Size</Button>
          </form>
          <div className="flex flex-wrap gap-2">
            {sizes.map((s) => (
              <span key={s.id} className="border border-hairline px-3 py-1 text-xs font-medium">
                {s.code} <span className="text-stone">({s.name})</span>
              </span>
            ))}
          </div>
        </section>

        <section className="space-y-5 border border-hairline bg-white p-6">
          <h2 className="text-xs font-medium uppercase tracking-nav text-obsidian">
            Colors ({colors.length})
          </h2>
          <form onSubmit={handleAddColor} className="grid gap-3 sm:grid-cols-4 sm:items-end">
            <div className="space-y-1">
              <Label>Name</Label>
              <Input value={colorName} onChange={(e) => setColorName(e.target.value)} required />
            </div>
            <div className="space-y-1">
              <Label>Slug</Label>
              <Input value={colorSlug} onChange={(e) => setColorSlug(e.target.value)} required />
            </div>
            <div className="space-y-1">
              <Label>Hex</Label>
              <Input value={colorHex} onChange={(e) => setColorHex(e.target.value)} required />
            </div>
            <Button type="submit">Add Color</Button>
          </form>
          <div className="flex flex-wrap gap-2">
            {colors.map((c) => (
              <span
                key={c.id}
                className="inline-flex items-center gap-1.5 border border-hairline px-3 py-1 text-xs"
              >
                <span
                  className="h-3 w-3 rounded-full border border-black/15"
                  style={{ backgroundColor: c.hex_code }}
                />
                {c.name}
              </span>
            ))}
          </div>
        </section>
      </div>
    </div>
  );
}

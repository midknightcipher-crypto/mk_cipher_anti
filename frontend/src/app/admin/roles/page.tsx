"use client";

import { useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { ApiClientError, apiFetch } from "@/lib/api-client";

interface RoleRow {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  permissions: string[];
}

export default function AdminRolesPage() {
  const [roles, setRoles] = useState<RoleRow[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void apiFetch<RoleRow[]>("/admin/roles")
      .then(setRoles)
      .catch((e) => setError(e instanceof ApiClientError ? e.message : "Requires roles.manage permission."));
  }, []);

  return (
    <div className="space-y-6">
      <h2 className="font-display text-3xl text-obsidian">Staff Roles &amp; Permissions</h2>
      {error ? <p className="border border-destructive/40 bg-white p-3 text-xs text-destructive">{error}</p> : null}

      <div className="grid gap-4 md:grid-cols-2">
        {roles.map((r) => (
          <div key={r.id} className="space-y-2 border border-hairline bg-white p-5 text-xs">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-medium text-obsidian">{r.name}</h3>
              <Badge variant="outline">{r.slug}</Badge>
            </div>
            {r.description ? <p className="text-stone">{r.description}</p> : null}
            <div className="flex flex-wrap gap-1 pt-2">
              {r.permissions.map((p) => (
                <span key={p} className="bg-alabaster px-2 py-0.5 font-mono text-[10px] text-obsidian">
                  {p}
                </span>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

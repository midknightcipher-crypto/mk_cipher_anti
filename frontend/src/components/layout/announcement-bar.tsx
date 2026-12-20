import Link from "next/link";
import { ArrowRight } from "lucide-react";

import type { AnnouncementConfig } from "@/types/storefront";

interface AnnouncementBarProps {
  announcement: AnnouncementConfig;
}

export function AnnouncementBar({ announcement }: AnnouncementBarProps) {
  if (!announcement.enabled || !announcement.message) {
    return null;
  }

  return (
    <div className="bg-obsidian text-white">
      <div className="container flex min-h-9 flex-wrap items-center justify-center gap-x-3 gap-y-1 py-2 text-center text-[11px] tracking-[0.12em]">
        <span className="uppercase text-neutral-200">{announcement.message}</span>
        {announcement.cta_label && announcement.cta_url ? (
          <Link
            href={announcement.cta_url}
            className="inline-flex items-center gap-1 border-b border-white/60 pb-px font-medium uppercase text-white transition-opacity hover:opacity-75"
          >
            {announcement.cta_label}
            <ArrowRight className="h-3 w-3" />
          </Link>
        ) : null}
      </div>
    </div>
  );
}

import Link from "next/link";

import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <div className="container flex min-h-[65vh] flex-col items-center justify-center py-20 text-center">
      <p className="text-[11px] font-medium uppercase tracking-[0.26em] text-stone">Error 404</p>
      <h1 className="mt-3 font-display text-5xl font-normal text-obsidian sm:text-6xl">
        Page Not Found
      </h1>
      <p className="mt-4 max-w-md text-sm leading-relaxed text-stone">
        The piece or page you are looking for may have moved, been archived, or does not exist.
      </p>
      <div className="mt-8 flex flex-wrap justify-center gap-3">
        <Link href="/">
          <Button size="lg">Return Home</Button>
        </Link>
        <Link href="/categories">
          <Button variant="outline" size="lg">
            Browse Catalog
          </Button>
        </Link>
      </div>
    </div>
  );
}

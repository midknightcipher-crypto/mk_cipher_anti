import * as React from "react";

import { cn } from "@/lib/utils";

const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className, type = "text", ...props }, ref) => (
    <input
      ref={ref}
      type={type}
      className={cn(
        "flex h-11 w-full rounded-sm border border-input bg-white px-3.5 py-2 text-sm text-obsidian placeholder:text-stone/70 transition-colors focus-visible:border-obsidian focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-obsidian disabled:cursor-not-allowed disabled:opacity-50",
        className,
      )}
      {...props}
    />
  ),
);
Input.displayName = "Input";

export { Input };

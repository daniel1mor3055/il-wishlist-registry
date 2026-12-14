"use client";

import { useSyncExternalStore } from "react";
import { createPortal } from "react-dom";
import { useTheme } from "@/components/ui/ThemeScope";

const noop = () => () => {};

/**
 * Renders on `document.body` so `fixed` resolves against the viewport, not a
 * transformed or z-indexed page ancestor. Repeats the surface type classes and
 * data-theme it leaves behind.
 */
export function Portal({ children }: { children: React.ReactNode }) {
  const theme = useTheme();
  const mounted = useSyncExternalStore(
    noop,
    () => true,
    () => false,
  );
  if (!mounted) return null;
  return createPortal(
    <div data-theme={theme ?? undefined} className="font-rubik text-charcoal antialiased">
      {children}
    </div>,
    document.body,
  );
}

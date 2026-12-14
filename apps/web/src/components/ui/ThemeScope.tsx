"use client";

import { createContext, useContext } from "react";
import type { ThemeName } from "@/lib/theme";

const ThemeContext = createContext<ThemeName | null>(null);

export function ThemeScope({
  theme,
  as = "div",
  className,
  children,
}: {
  theme: ThemeName;
  as?: "div" | "main";
  className?: string;
  children: React.ReactNode;
}) {
  const Tag = as;
  return (
    <ThemeContext.Provider value={theme}>
      <Tag data-theme={theme} className={className}>
        {children}
      </Tag>
    </ThemeContext.Provider>
  );
}

export function useTheme(): ThemeName | null {
  return useContext(ThemeContext);
}

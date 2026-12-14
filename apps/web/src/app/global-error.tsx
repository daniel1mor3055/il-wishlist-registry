"use client";

import { copy } from "@/lib/copy";

// Replaces the root layout, so globals.css and the fonts are not loaded here.
export default function GlobalError({ retry }: { error: Error; retry: () => void }) {
  return (
    <html lang="he" dir="rtl">
      <body
        style={{
          margin: 0,
          minHeight: "100dvh",
          display: "grid",
          placeItems: "center",
          padding: "24px",
          background: "#fbf6f4",
          color: "#252324",
          fontFamily: "system-ui, -apple-system, 'Segoe UI', Arial, sans-serif",
          textAlign: "center",
        }}
      >
        <title>{copy.common.footer}</title>
        <main style={{ maxWidth: 440 }}>
          <h1 style={{ fontSize: 24, fontWeight: 500, margin: 0 }}>
            {copy.errors.title}
          </h1>
          <p style={{ marginTop: 8, color: "#6b6669" }}>{copy.errors.globalLead}</p>
          <button
            type="button"
            onClick={() => retry()}
            style={{
              marginTop: 24,
              minHeight: 48,
              padding: "0 32px",
              border: 0,
              borderRadius: 999,
              background: "#6e3264",
              color: "#ffffff",
              font: "inherit",
              fontWeight: 500,
              cursor: "pointer",
            }}
          >
            {copy.errors.retry}
          </button>
        </main>
      </body>
    </html>
  );
}

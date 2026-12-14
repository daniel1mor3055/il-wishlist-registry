import path from "node:path";
import type { NextConfig } from "next";

// Report-only until the console stays quiet; dev needs 'unsafe-eval' for React's error overlay.
// Raw <img> covers can be legacy URLs on unsplash; next/image goes through /_next/image.
const contentSecurityPolicy = [
  "default-src 'self'",
  "img-src 'self' https://cdn.shopify.com https://images.unsplash.com data: blob:",
  "style-src 'self' 'unsafe-inline'",
  `script-src 'self' 'unsafe-inline'${process.env.NODE_ENV === "development" ? " 'unsafe-eval'" : ""}`,
  "font-src 'self' data:",
  "connect-src 'self'",
  "object-src 'none'",
  "frame-ancestors 'none'",
  "base-uri 'self'",
  "form-action 'self'",
].join("; ");

const securityHeaders = [
  { key: "Content-Security-Policy-Report-Only", value: contentSecurityPolicy },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "X-Frame-Options", value: "DENY" },
  {
    key: "Permissions-Policy",
    value: "camera=(), microphone=(), geolocation=(), payment=()",
  },
  { key: "Strict-Transport-Security", value: "max-age=31536000; includeSubDomains" },
];

const nextConfig: NextConfig = {
  devIndicators: false,
  output: "standalone",
  // npm workspace: `next` is hoisted to the repo root's node_modules.
  outputFileTracingRoot: path.join(__dirname, "../.."),
  poweredByHeader: false,
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
  images: {
    remotePatterns: [
      // Product images come from each chain's own Shopify CDN, which is what a
      // real integration would serve. Per D22 the catalog data itself is a
      // local snapshot; only the images are remote.
      { protocol: "https", hostname: "cdn.shopify.com" },
      // Cover photos for the demo registries.
      { protocol: "https", hostname: "images.unsplash.com" },
    ],
  },
};

export default nextConfig;

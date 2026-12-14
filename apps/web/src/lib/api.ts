import { cache } from "react";
import type { PublicRegistry } from "./types";
import { apiHeaders, apiOrigin } from "./upstream";

/**
 * The public read path. Server-only; the browser never learns the API origin.
 *
 * `cache()` because generateMetadata and the page both read it, and a fetch
 * with a signal is not memoized by Next.
 */
export const getPublicRegistry = cache(
  async (slug: string): Promise<PublicRegistry | null> => {
    const url = `${apiOrigin()}/api/v1/public/registries/${encodeURIComponent(slug)}`;

    // Never cached. Claim state changes while guests are on the page, and showing
    // an item as available after someone took it is the one error that costs a
    // duplicate gift. A hung API throws on timeout, into the error boundary.
    const response = await fetch(url, {
      headers: apiHeaders(),
      cache: "no-store",
      signal: AbortSignal.timeout(8_000),
    });

    // An unpublished registry answers 404 as well, deliberately (D30).
    if (response.status === 404) return null;

    if (!response.ok) {
      // Deliberately not notFound(): "maybe the link was truncated" would be a
      // lie about a failing API, and the guest would retype a correct link.
      throw new Error(`Registry read failed for ${slug}: HTTP ${response.status}`);
    }

    return (await response.json()) as PublicRegistry;
  },
);

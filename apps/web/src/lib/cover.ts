import type { Cover } from "@/lib/types";

/**
 * The original teddy file. Screens use `/covers/teddy.jpg` (the same picture);
 * this path stays so an older link still resolves.
 */
export const DEFAULT_COVER_PATH = "/cover-default.jpg";

const TEDDY = "/covers/teddy.jpg";

export function coverIsCustom(cover: Pick<Cover, "kind"> | null | undefined): boolean {
  return cover?.kind === "upload" || cover?.kind === "url";
}

/** Guest upload URLs are same-origin. `owner` is the unpublished preview. */
export function coverSrc(
  cover: Cover | null | undefined,
  slug: string,
  options?: { owner?: boolean },
): string {
  if (cover?.kind === "upload" && cover.version != null) {
    const version = encodeURIComponent(String(cover.version));
    if (options?.owner) return `/editor/cover?v=${version}`;
    return `/r/${encodeURIComponent(slug)}/cover?v=${version}`;
  }
  if (cover?.kind === "preset" && cover.preset) {
    return `/covers/${encodeURIComponent(cover.preset)}.jpg`;
  }
  if (cover?.kind === "url") {
    const trimmed = cover.url?.trim();
    if (trimmed) return trimmed;
  }
  return TEDDY;
}

export function coverFrameStyle(focusX: number, focusY: number, zoom: number) {
  const at = `${focusX * 100}% ${focusY * 100}%`;
  return {
    objectFit: "cover" as const,
    objectPosition: at,
    transform: `scale(${zoom})`,
    transformOrigin: at,
  };
}

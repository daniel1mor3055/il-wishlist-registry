import type { OwnerItem } from "./types";

/** Hidden items do not count, so a product removed from the list can be added again (D45). */
export function onListKeys(items: OwnerItem[]): string[] {
  return items
    .filter((item) => item.isActive && item.externalId)
    .map((item) => `${item.chainSlug ?? ""}:${item.externalId}`);
}

export function isOnList(
  keys: ReadonlySet<string>,
  chainSlug: string,
  externalId: string,
) {
  return keys.has(`${chainSlug}:${externalId}`) || keys.has(`:${externalId}`);
}

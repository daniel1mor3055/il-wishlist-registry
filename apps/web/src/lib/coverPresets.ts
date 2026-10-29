import { copy } from "@/lib/copy";

/** Adding a ready cover is one entry here plus a file in `public/covers`. */
export const COVER_PRESETS = [
  { id: "teddy", src: "/covers/teddy.jpg", alt: copy.hero.defaultCoverAlt },
] as const;

export type CoverPresetId = (typeof COVER_PRESETS)[number]["id"];

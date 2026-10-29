import { coverFrameStyle } from "@/lib/cover";

/** The guest hero's arch. The editor positioner uses this same frame (D64). */
export function ArchPhoto({
  src,
  alt,
  focusX,
  focusY,
  zoom,
  sizes,
  priority = false,
  frameRef,
}: {
  src: string;
  alt: string;
  focusX: number;
  focusY: number;
  zoom: number;
  sizes?: string;
  priority?: boolean;
  frameRef?: React.Ref<HTMLSpanElement>;
}) {
  return (
    <span
      ref={frameRef}
      className="relative z-10 block h-[268px] w-[224px] overflow-hidden rounded-[999px_999px_28px_28px] border-[6px] border-paper bg-paper shadow-lift-md lg:h-[430px] lg:w-[360px] lg:border-8"
    >
      {/* eslint-disable-next-line @next/next/no-img-element -- focus and zoom are CSS on the guest bytes */}
      <img
        src={src}
        alt={alt}
        sizes={sizes}
        draggable={false}
        data-testid="cover-photo"
        fetchPriority={priority ? "high" : "auto"}
        loading={priority ? "eager" : "lazy"}
        decoding="async"
        className="absolute inset-0 size-full max-w-none object-cover"
        style={coverFrameStyle(focusX, focusY, zoom)}
      />
    </span>
  );
}

"use client";

import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { clearCover, patchRegistry } from "@/app/editor/actions";
import { ArchPhoto } from "@/components/registry/ArchPhoto";
import { Sheet } from "@/components/sheets/SheetShell";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { SavedStatus } from "@/components/ui/SavedStatus";
import { Icon } from "@/components/ui/Sprite";
import { coverIsCustom, coverSrc } from "@/lib/cover";
import { COVER_PRESETS } from "@/lib/coverPresets";
import { copy, errorCopy } from "@/lib/copy";
import { prepareCoverFile } from "@/lib/prepareCover";
import type { Cover } from "@/lib/types";

const NUDGE_PX = 16;

function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, value));
}

function placedImage(
  imageW: number,
  imageH: number,
  frameW: number,
  frameH: number,
  focusX: number,
  focusY: number,
  zoom: number,
) {
  const coverScale = Math.max(frameW / imageW, frameH / imageH);
  const width = imageW * coverScale * zoom;
  const height = imageH * coverScale * zoom;
  return {
    left: focusX * (frameW - width),
    top: focusY * (frameH - height),
    width,
    height,
  };
}

function focusAfterDrag(
  startFocusX: number,
  startFocusY: number,
  dx: number,
  dy: number,
  frameW: number,
  frameH: number,
  imageW: number,
  imageH: number,
  zoom: number,
) {
  const start = placedImage(
    imageW,
    imageH,
    frameW,
    frameH,
    startFocusX,
    startFocusY,
    zoom,
  );
  const denomX = frameW - start.width;
  const denomY = frameH - start.height;
  return {
    focusX: denomX === 0 ? startFocusX : clamp((start.left + dx) / denomX, 0, 1),
    focusY: denomY === 0 ? startFocusY : clamp((start.top + dy) / denomY, 0, 1),
  };
}

function coverAlt(cover: Cover, coupleNames: string) {
  return coverIsCustom(cover)
    ? copy.hero.photoAlt(coupleNames)
    : copy.hero.defaultCoverAlt;
}

function Positioner({
  src,
  alt,
  cover,
  onSave,
  onCancel,
}: {
  src: string;
  alt: string;
  cover: Cover;
  onSave: (
    focusX: number,
    focusY: number,
    zoom: number,
  ) => Promise<{ ok: true } | { ok: false; error: string }>;
  onCancel: () => void;
}) {
  const stageRef = useRef<HTMLDivElement>(null);
  const frameRef = useRef<HTMLSpanElement>(null);
  const points = useRef(new Map<number, { x: number; y: number }>());
  const gesture = useRef<
    | { type: "drag"; id: number; x: number; y: number; focusX: number; focusY: number }
    | { type: "pinch"; distance: number; zoom: number }
    | null
  >(null);
  const [focusX, setFocusX] = useState(cover.focusX);
  const [focusY, setFocusY] = useState(cover.focusY);
  const [zoom, setZoom] = useState(cover.zoom);
  const [natural, setNatural] = useState<{ w: number; h: number } | null>(null);
  const [bleed, setBleed] = useState<{
    left: number;
    top: number;
    width: number;
    height: number;
  } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const live = useRef({ focusX, focusY, zoom });

  useLayoutEffect(() => {
    live.current = { focusX, focusY, zoom };
  }, [focusX, focusY, zoom]);

  useEffect(() => {
    stageRef.current?.focus();
  }, []);

  useEffect(() => {
    let cancelled = false;
    const img = new window.Image();
    img.onload = () => {
      if (!cancelled) setNatural({ w: img.naturalWidth, h: img.naturalHeight });
    };
    img.src = src;
    return () => {
      cancelled = true;
    };
  }, [src]);

  useLayoutEffect(() => {
    const frame = frameRef.current;
    if (!frame || !natural || natural.w < 1 || natural.h < 1) return;
    const measure = () => {
      if (frame.clientWidth < 1 || frame.clientHeight < 1) return;
      const borderX = (frame.offsetWidth - frame.clientWidth) / 2;
      const borderY = (frame.offsetHeight - frame.clientHeight) / 2;
      const placed = placedImage(
        natural.w,
        natural.h,
        frame.clientWidth,
        frame.clientHeight,
        focusX,
        focusY,
        zoom,
      );
      setBleed({
        left: borderX + placed.left,
        top: borderY + placed.top,
        width: placed.width,
        height: placed.height,
      });
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(frame);
    return () => observer.disconnect();
  }, [natural, focusX, focusY, zoom]);

  function syncGesture() {
    const entries = [...points.current.entries()];
    if (entries.length >= 2) {
      const first = entries[0]?.[1];
      const second = entries[1]?.[1];
      if (!first || !second) return;
      gesture.current = {
        type: "pinch",
        distance: Math.max(Math.hypot(first.x - second.x, first.y - second.y), 1),
        zoom: live.current.zoom,
      };
      return;
    }
    if (entries.length === 1) {
      const entry = entries[0];
      if (!entry) return;
      const [id, point] = entry;
      gesture.current = {
        type: "drag",
        id,
        x: point.x,
        y: point.y,
        focusX: live.current.focusX,
        focusY: live.current.focusY,
      };
      return;
    }
    gesture.current = null;
  }

  function moveFocus(dx: number, dy: number, originX: number, originY: number) {
    const frame = frameRef.current;
    if (!frame || !natural) return;
    const next = focusAfterDrag(
      originX,
      originY,
      dx,
      dy,
      frame.clientWidth,
      frame.clientHeight,
      natural.w,
      natural.h,
      live.current.zoom,
    );
    setFocusX(next.focusX);
    setFocusY(next.focusY);
  }

  function onPointerDown(event: React.PointerEvent<HTMLDivElement>) {
    if (event.pointerType === "mouse" && event.button !== 0) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    points.current.set(event.pointerId, { x: event.clientX, y: event.clientY });
    syncGesture();
  }

  function onPointerMove(event: React.PointerEvent<HTMLDivElement>) {
    if (!points.current.has(event.pointerId)) return;
    points.current.set(event.pointerId, { x: event.clientX, y: event.clientY });
    const current = gesture.current;
    if (!current) return;
    if (current.type === "pinch") {
      const pts = [...points.current.values()];
      const first = pts[0];
      const second = pts[1];
      if (!first || !second) return;
      const distance = Math.hypot(first.x - second.x, first.y - second.y);
      setZoom(clamp(current.zoom * (distance / current.distance), 1, 3));
      return;
    }
    if (current.id !== event.pointerId) return;
    moveFocus(
      event.clientX - current.x,
      event.clientY - current.y,
      current.focusX,
      current.focusY,
    );
  }

  function onPointerEnd(event: React.PointerEvent<HTMLDivElement>) {
    points.current.delete(event.pointerId);
    syncGesture();
  }

  function onKeyDown(event: React.KeyboardEvent<HTMLDivElement>) {
    const moves: Record<string, [number, number]> = {
      ArrowLeft: [-NUDGE_PX, 0],
      ArrowRight: [NUDGE_PX, 0],
      ArrowUp: [0, -NUDGE_PX],
      ArrowDown: [0, NUDGE_PX],
    };
    const move = moves[event.key];
    if (!move) return;
    event.preventDefault();
    moveFocus(move[0], move[1], live.current.focusX, live.current.focusY);
  }

  async function save() {
    setPending(true);
    setError(null);
    const result = await onSave(focusX, focusY, zoom);
    if (!result.ok) {
      setPending(false);
      setError(result.error);
    }
  }

  return (
    <Sheet
      onClose={pending ? () => {} : onCancel}
      labelledBy="cover-position-title"
      trapFocus
      cta={
        <div className="grid gap-2 border-t border-hairline px-5 py-4 sm:grid-cols-2 lg:px-8">
          <Button type="button" onClick={save} pending={pending}>
            {pending ? copy.editor.story.saving : copy.editor.story.save}
          </Button>
          <Button type="button" variant="secondary" onClick={onCancel} disabled={pending}>
            {copy.editor.story.cancel}
          </Button>
        </div>
      }
    >
      <div className="px-5 pb-6 pt-5 lg:px-8 lg:pt-7">
        <span
          aria-hidden="true"
          className="mx-auto mb-4 block h-1.5 w-10 rounded-full bg-hairline-strong lg:hidden"
        />
        <h2
          id="cover-position-title"
          className="pe-12 text-title font-medium text-graphite"
        >
          {copy.editor.story.positionTitle}
        </h2>
        <p className="mt-1 text-fine text-slate">{copy.editor.story.positionHint}</p>
        <div
          ref={stageRef}
          data-testid="cover-positioner"
          tabIndex={0}
          aria-label={copy.editor.story.positionTitle}
          onPointerDown={onPointerDown}
          onPointerMove={onPointerMove}
          onPointerUp={onPointerEnd}
          onPointerCancel={onPointerEnd}
          onKeyDown={onKeyDown}
          className="focus-ring relative mx-auto mt-4 w-fit overflow-hidden rounded-sheet bg-ink p-6 touch-none select-none"
        >
          <div className="relative">
            {bleed ? (
              // eslint-disable-next-line @next/next/no-img-element -- the dimmed full photo around the arch
              <img
                src={src}
                alt=""
                aria-hidden
                draggable={false}
                className="pointer-events-none absolute z-0 max-w-none"
                style={{
                  left: bleed.left,
                  top: bleed.top,
                  width: bleed.width,
                  height: bleed.height,
                }}
              />
            ) : null}
            <ArchPhoto
              src={src}
              alt={alt}
              focusX={focusX}
              focusY={focusY}
              zoom={zoom}
              sizes="(max-width: 1024px) 224px, 360px"
              frameRef={frameRef}
            />
            <div className="pointer-events-none absolute inset-0 z-20 rounded-[999px_999px_28px_28px] border-2 border-dashed border-paper shadow-[0_0_0_999px_rgba(0,0,0,0.55)]" />
          </div>
        </div>
        <label htmlFor="cover-zoom" className="mt-4 block text-start">
          <span className="text-fine font-medium text-slate">
            {copy.editor.story.zoom}
          </span>
          <input
            id="cover-zoom"
            type="range"
            min={1}
            max={3}
            step={0.01}
            value={zoom}
            onChange={(event) => setZoom(Number(event.target.value))}
            className="mt-2 w-full accent-brand-deep"
          />
        </label>
        {error ? (
          <div className="mt-4">
            <Alert>{error}</Alert>
          </div>
        ) : null}
      </div>
    </Sheet>
  );
}

export function CoverEditor({
  slug,
  coupleNames,
  cover: initial,
}: {
  slug: string;
  coupleNames: string;
  cover: Cover;
}) {
  const router = useRouter();
  const fileRef = useRef<HTMLInputElement>(null);
  const [cover, setCover] = useState(initial);
  const [prevInitial, setPrevInitial] = useState(initial);
  const [open, setOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [removing, setRemoving] = useState(false);
  const [presetId, setPresetId] = useState<string | null>(null);
  if (initial !== prevInitial) {
    setPrevInitial(initial);
    setCover(initial);
  }
  const src = coverSrc(cover, slug, { owner: true });
  const alt = coverAlt(cover, coupleNames);
  const removable = coverIsCustom(cover);

  async function onFile(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setError(null);
    setSaved(false);
    setUploading(true);
    try {
      const prepared = await prepareCoverFile(file);
      const body = new FormData();
      body.append("file", prepared);
      const response = await fetch("/editor/cover", { method: "POST", body });
      if (response.status === 401) {
        router.push("/editor/enter");
        return;
      }
      const payload = (await response.json().catch(() => null)) as {
        cover?: Cover;
        detail?: { code?: string };
      } | null;
      if (!response.ok || !payload?.cover) {
        setError(errorCopy(payload?.detail?.code));
        return;
      }
      setCover(payload.cover);
      setOpen(true);
      router.refresh();
    } catch {
      setError(copy.shell.genericError);
    } finally {
      setUploading(false);
    }
  }

  async function choosePreset(id: string) {
    setError(null);
    setSaved(false);
    setPresetId(id);
    const result = await patchRegistry({ coverPreset: id });
    setPresetId(null);
    if (!result.ok) {
      setError(result.error);
      return;
    }
    setCover(result.data.cover);
    setSaved(true);
    router.refresh();
  }

  async function remove() {
    setError(null);
    setSaved(false);
    setRemoving(true);
    const result = await clearCover();
    setRemoving(false);
    if (!result.ok) {
      setError(result.error);
      return;
    }
    setCover(result.data);
    setSaved(true);
    router.refresh();
  }

  async function savePlacement(focusX: number, focusY: number, zoom: number) {
    const result = await patchRegistry({
      coverFocusX: focusX,
      coverFocusY: focusY,
      coverZoom: zoom,
    });
    if (!result.ok) return result;
    setCover(result.data.cover);
    setSaved(true);
    setOpen(false);
    router.refresh();
    return { ok: true as const };
  }

  return (
    <section className="rounded-sheet bg-paper px-5 py-5 shadow-lift-md lg:px-8 lg:py-6">
      <h2 className="text-title font-medium text-graphite">
        {copy.editor.story.coverTitle}
      </h2>
      <div className="mt-4 flex justify-center">
        <ArchPhoto
          src={src}
          alt={alt}
          focusX={cover.focusX}
          focusY={cover.focusY}
          zoom={cover.zoom}
          sizes="(max-width: 1024px) 224px, 360px"
          priority
        />
      </div>
      <input
        ref={fileRef}
        type="file"
        accept="image/*,.heic,.heif"
        className="sr-only"
        aria-label={copy.editor.story.upload}
        onChange={onFile}
      />
      <div className="mt-4 grid gap-2 sm:grid-cols-2">
        <Button
          type="button"
          onClick={() => fileRef.current?.click()}
          pending={uploading}
        >
          {uploading ? copy.editor.story.uploading : copy.editor.story.upload}
        </Button>
        <Button
          type="button"
          variant="secondary"
          onClick={() => setOpen(true)}
          disabled={uploading}
        >
          {copy.editor.story.reposition}
        </Button>
      </div>
      {removable || saved ? (
        <div className="mt-3 flex min-h-11 items-center justify-between gap-3">
          {saved ? <SavedStatus>{copy.editor.story.saved}</SavedStatus> : <span />}
          {removable ? (
            <button
              type="button"
              onClick={remove}
              disabled={removing || uploading}
              aria-busy={removing || undefined}
              className="focus-ring inline-flex h-11 shrink-0 items-center rounded-pill px-4 text-copy font-medium text-alert-ink hover:bg-alert-wash disabled:opacity-60 motion-safe:transition-colors"
            >
              {copy.editor.story.remove}
            </button>
          ) : null}
        </div>
      ) : null}
      {error ? (
        <div className="mt-4">
          <Alert>{error}</Alert>
        </div>
      ) : null}
      {COVER_PRESETS.length > 1 ? (
        <section
          aria-labelledby="cover-presets-title"
          className="mt-6 border-t border-hairline pt-5"
        >
          <h3 id="cover-presets-title" className="text-fine font-medium text-slate">
            {copy.editor.story.presetsLabel}
          </h3>
          <ul className="mt-3 grid grid-cols-3 gap-3 sm:grid-cols-4">
            {COVER_PRESETS.map((preset) => {
              const selected = cover.kind === "preset" && cover.preset === preset.id;
              return (
                <li key={preset.id}>
                  <button
                    type="button"
                    aria-pressed={selected}
                    disabled={presetId !== null}
                    onClick={() => choosePreset(preset.id)}
                    className={`press focus-ring relative block w-full overflow-hidden rounded-[999px_999px_14px_14px] border-[3px] bg-paper ${
                      selected ? "border-brand-deep" : "border-hairline"
                    }`}
                  >
                    {/* eslint-disable-next-line @next/next/no-img-element -- preset files are local */}
                    <img
                      src={preset.src}
                      alt={preset.alt}
                      className="aspect-[224/268] w-full object-cover"
                    />
                    {selected ? (
                      <span
                        aria-hidden="true"
                        className="absolute bottom-2 start-2 grid size-6 place-items-center rounded-full bg-brand-deep text-paper"
                      >
                        <Icon name="ic-check" className="size-3.5" />
                      </span>
                    ) : null}
                  </button>
                </li>
              );
            })}
          </ul>
        </section>
      ) : null}
      {open ? (
        <Positioner
          src={src}
          alt={alt}
          cover={cover}
          onSave={savePlacement}
          onCancel={() => setOpen(false)}
        />
      ) : null}
    </section>
  );
}

"use client";

import {
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  useState,
  type Dispatch,
  type KeyboardEvent,
  type ReactNode,
  type SetStateAction,
} from "react";
import { createPortal } from "react-dom";
import { Icon } from "@/components/ui/Sprite";
import { copy } from "@/lib/copy";
import {
  buildMonthGrid,
  formatIsoDate,
  initialCursor,
  isIsoInRange,
  monthIsReachable,
  monthKey,
  parseIsoDate,
  shiftCursor,
  shiftCursorMonth,
  startOfMonth,
  toIsoDate,
} from "@/lib/dates";

const monthYear = new Intl.DateTimeFormat("he-IL", { month: "long", year: "numeric" });
const monthName = new Intl.DateTimeFormat("he-IL", { month: "long" });
const DESKTOP = "(min-width: 64rem)";
const POPOVER_HEIGHT_ESTIMATE = 460;

type Anchor = {
  start: number;
  width: number;
  top?: number;
  bottom?: number;
  maxHeight?: number;
};

function readAnchor(field: HTMLElement, contentHeight: number): Anchor {
  const rect = field.getBoundingClientRect();
  const margin = 8;
  const width = Math.min(Math.max(rect.width, 336), window.innerWidth - margin * 2);
  let start = window.innerWidth - rect.right;
  const maxStart = window.innerWidth - width - margin;
  if (start > maxStart) start = Math.max(margin, maxStart);
  if (start < margin) start = margin;

  const spaceBelow = window.innerHeight - rect.bottom - margin * 2;
  const spaceAbove = rect.top - margin * 2;
  if (contentHeight <= spaceBelow) {
    return { start, width, top: rect.bottom + margin };
  }
  if (contentHeight <= spaceAbove) {
    return { start, width, bottom: window.innerHeight - rect.top + margin };
  }
  const room = Math.max(spaceBelow, spaceAbove);
  if (room >= 280) {
    if (spaceBelow >= spaceAbove) {
      return { start, width, top: rect.bottom + margin, maxHeight: room };
    }
    return {
      start,
      width,
      bottom: window.innerHeight - rect.top + margin,
      maxHeight: room,
    };
  }
  return { start, width, top: margin, maxHeight: window.innerHeight - margin * 2 };
}

function placeAnchor(
  field: HTMLElement | null,
  dialog: HTMLElement | null,
  setAnchor: Dispatch<SetStateAction<Anchor | null>>,
) {
  if (!field) return;
  // scrollHeight ignores maxHeight, so clipping doesn't flip the popover.
  const contentHeight = dialog?.scrollHeight ?? POPOVER_HEIGHT_ESTIMATE;
  const next = readAnchor(field, contentHeight);
  setAnchor((current) =>
    current &&
    current.top === next.top &&
    current.bottom === next.bottom &&
    current.maxHeight === next.maxHeight &&
    current.start === next.start &&
    current.width === next.width
      ? current
      : next,
  );
}

function hebrewDayLabel(date: Date): string {
  const weekday = copy.datePicker.weekdays[date.getDay()]?.long ?? "";
  return `${weekday}, ${date.getDate()} ב${monthName.format(date)} ${date.getFullYear()}`;
}

function dayClass(state: {
  selected: boolean;
  today: boolean;
  outside: boolean;
  enabled: boolean;
}): string {
  const base =
    "press focus-ring grid size-10 place-items-center rounded-pill text-copy motion-safe:transition-colors [@media(max-height:560px)]:size-9";
  if (!state.enabled) return `${base} text-pebble`;
  if (state.selected) {
    return `${base} bg-brand-deep text-paper${state.today ? " ring-2 ring-inset ring-paper" : ""}`;
  }
  if (state.today) {
    return `${base} text-graphite ring-2 ring-inset ring-brand-deep hover:bg-brand-softer`;
  }
  if (state.outside) return `${base} text-slate hover:bg-cloud`;
  return `${base} text-graphite hover:bg-brand-softer`;
}

function trapTab(event: KeyboardEvent<HTMLDivElement>, root: HTMLElement | null) {
  if (!root) return;
  const items = [
    ...root.querySelectorAll<HTMLElement>('button:not([disabled]):not([tabindex="-1"])'),
  ].filter((node) => node.getClientRects().length > 0);
  if (items.length === 0) {
    event.preventDefault();
    return;
  }
  const first = items[0];
  const last = items[items.length - 1];
  const active = document.activeElement;
  if (event.shiftKey) {
    if (active === first || !root.contains(active)) {
      event.preventDefault();
      last.focus();
    }
    return;
  }
  if (active === last) {
    event.preventDefault();
    first.focus();
  }
}

const navClass =
  "press focus-ring grid size-11 shrink-0 place-items-center rounded-full text-brand-deep hover:bg-brand-softer disabled:text-pebble disabled:hover:bg-transparent motion-safe:transition-colors";

const popoverClass =
  "sheet-panel fixed z-50 rounded-sheet bg-paper p-4 shadow-lift-md outline-none overflow-y-auto overscroll-contain";

const sheetClass =
  "sheet-panel fixed inset-x-0 bottom-0 z-50 max-h-[calc(100dvh-0.5rem)] overflow-y-auto overscroll-contain rounded-t-sheet bg-paper px-4 pb-5 pt-5 shadow-lift-md outline-none [@media(max-height:560px)]:pt-3 [@media(max-height:560px)]:pb-3";

export function DatePicker({
  label,
  name,
  value,
  onChange,
  min,
  max,
  hint,
  error,
  id,
  required = false,
}: {
  label: string;
  name?: string;
  value: string;
  onChange: (value: string) => void;
  min?: string;
  max?: string;
  hint?: ReactNode;
  error?: string | null;
  id?: string;
  required?: boolean;
}) {
  const generatedId = useId();
  const labelId = useId();
  const valueId = useId();
  const hintId = useId();
  const errorId = useId();
  const dialogId = useId();
  const monthId = useId();
  const fieldId = id ?? generatedId;
  const fieldRef = useRef<HTMLButtonElement>(null);
  const dialogRef = useRef<HTMLDivElement>(null);
  const focusIso = useRef<string | null>(null);
  const [open, setOpen] = useState(false);
  const [desktop, setDesktop] = useState(false);
  const [anchor, setAnchor] = useState<Anchor | null>(null);
  const [focusTick, setFocusTick] = useState(0);
  const [cursor, setCursor] = useState(() => initialCursor(value, min, max));
  const [month, setMonth] = useState(() =>
    startOfMonth(parseIsoDate(value) ?? new Date()),
  );

  const minIso = min && parseIsoDate(min) ? min : undefined;
  const maxIso = max && parseIsoDate(max) ? max : undefined;
  const display = formatIsoDate(value);
  const describedBy =
    [hint ? hintId : null, error ? errorId : null].filter(Boolean).join(" ") || undefined;
  const fieldClass = error
    ? "focus-ring mt-1.5 flex h-14 w-full items-center rounded-tile border-2 border-alert bg-alert-wash px-4 text-start text-copy text-graphite outline-none focus:bg-paper"
    : "focus-ring mt-1.5 flex h-14 w-full items-center rounded-tile bg-cloud px-4 text-start text-copy text-graphite outline-none focus:bg-paper";

  function closePicker() {
    setOpen(false);
    fieldRef.current?.focus();
  }

  function openPicker() {
    const next = initialCursor(value, minIso, maxIso);
    const date = parseIsoDate(next) ?? new Date();
    const field = fieldRef.current;
    setDesktop(window.matchMedia(DESKTOP).matches);
    if (field) setAnchor(readAnchor(field, POPOVER_HEIGHT_ESTIMATE));
    setCursor(next);
    setMonth(startOfMonth(date));
    focusIso.current = next;
    setFocusTick((tick) => tick + 1);
    setOpen(true);
  }

  function commitCursor(next: string | null, focus: boolean) {
    if (!next) return;
    const date = parseIsoDate(next);
    if (!date) return;
    setCursor(next);
    setMonth(startOfMonth(date));
    if (!focus) return;
    focusIso.current = next;
    setFocusTick((tick) => tick + 1);
  }

  function choose(iso: string) {
    if (!isIsoInRange(iso, minIso, maxIso)) return;
    onChange(iso);
    closePicker();
  }

  function onDialogKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation();
      closePicker();
      return;
    }
    if (event.key === "Tab") {
      trapTab(event, dialogRef.current);
      return;
    }
    // ArrowLeft moves forward: the grid is RTL, so left is the next day.
    const dayDelta: Record<string, number> = {
      ArrowLeft: 1,
      ArrowRight: -1,
      ArrowDown: 7,
      ArrowUp: -7,
    };
    if (event.key in dayDelta) {
      event.preventDefault();
      commitCursor(shiftCursor(cursor, dayDelta[event.key], minIso, maxIso), true);
      return;
    }
    if (event.key === "PageDown" || event.key === "PageUp") {
      event.preventDefault();
      const delta = event.key === "PageDown" ? 1 : -1;
      commitCursor(shiftCursorMonth(cursor, delta, minIso, maxIso), true);
    }
  }

  useEffect(() => {
    if (!open) return;
    const iso = focusIso.current;
    if (!iso) return;
    const node = dialogRef.current?.querySelector<HTMLButtonElement>(
      `[data-date="${iso}"]:not([disabled])`,
    );
    if (node) node.focus();
    else dialogRef.current?.focus();
  }, [open, focusTick]);

  useEffect(() => {
    if (!open) return;
    const onKey = (event: globalThis.KeyboardEvent) => {
      if (event.key !== "Escape" || event.defaultPrevented) return;
      event.preventDefault();
      setOpen(false);
      fieldRef.current?.focus();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open]);

  useLayoutEffect(() => {
    if (!open) return;
    placeAnchor(fieldRef.current, dialogRef.current, setAnchor);
  }, [open, desktop, month]);

  useEffect(() => {
    if (!open) return;
    const query = window.matchMedia(DESKTOP);
    const update = () => {
      setDesktop(query.matches);
      placeAnchor(fieldRef.current, dialogRef.current, setAnchor);
    };
    update();
    query.addEventListener("change", update);
    window.addEventListener("resize", update);
    window.addEventListener("scroll", update, true);
    return () => {
      query.removeEventListener("change", update);
      window.removeEventListener("resize", update);
      window.removeEventListener("scroll", update, true);
    };
  }, [open]);

  useEffect(() => {
    if (!open || desktop) return;
    const root = document.documentElement;
    const previous = root.style.overflow;
    root.style.overflow = "hidden";
    return () => {
      root.style.overflow = previous;
    };
  }, [open, desktop]);

  const todayIso = toIsoDate(new Date());
  const days = buildMonthGrid(month);
  const weeks: Date[][] = [];
  for (let index = 0; index < days.length; index += 7) {
    weeks.push(days.slice(index, index + 7));
  }
  const prevMonth = new Date(month.getFullYear(), month.getMonth() - 1, 1);
  const nextMonth = new Date(month.getFullYear(), month.getMonth() + 1, 1);

  // Portaled: editor cards use overflow-hidden, which would clip an anchored popover.
  const popup = (
    <>
      <div
        className={
          desktop ? "fixed inset-0 z-40" : "sheet-scrim fixed inset-0 z-40 bg-graphite/55"
        }
        onClick={closePicker}
        aria-hidden="true"
      />
      <div
        ref={dialogRef}
        id={dialogId}
        role="dialog"
        aria-modal="true"
        aria-label={copy.datePicker.dialogLabel}
        dir="rtl"
        tabIndex={-1}
        onKeyDown={onDialogKeyDown}
        style={
          desktop && anchor
            ? {
                insetInlineStart: anchor.start,
                width: anchor.width,
                ...(anchor.top !== undefined ? { top: anchor.top } : {}),
                ...(anchor.bottom !== undefined ? { bottom: anchor.bottom } : {}),
                ...(anchor.maxHeight !== undefined
                  ? { maxHeight: anchor.maxHeight }
                  : {}),
              }
            : undefined
        }
        className={desktop ? popoverClass : sheetClass}
      >
        <div className="flex items-center gap-1">
          <button
            type="button"
            className={navClass}
            aria-label={copy.datePicker.prevMonth}
            disabled={!monthIsReachable(prevMonth, minIso, maxIso)}
            onClick={() =>
              commitCursor(shiftCursorMonth(cursor, -1, minIso, maxIso), false)
            }
          >
            <Icon name="ic-chev-start" className="size-5" />
          </button>
          <div
            id={monthId}
            className="min-w-0 flex-1 text-center text-copy font-medium text-graphite"
          >
            {monthYear.format(month)}
          </div>
          <button
            type="button"
            className={navClass}
            aria-label={copy.datePicker.nextMonth}
            disabled={!monthIsReachable(nextMonth, minIso, maxIso)}
            onClick={() =>
              commitCursor(shiftCursorMonth(cursor, 1, minIso, maxIso), false)
            }
          >
            <Icon name="ic-chev-end" className="size-5" />
          </button>
        </div>
        <div
          role="grid"
          aria-labelledby={monthId}
          data-month={monthKey(month)}
          className="mt-3"
        >
          <div role="row" className="grid grid-cols-7">
            {copy.datePicker.weekdays.map((day) => (
              <div
                key={day.long}
                role="columnheader"
                aria-label={day.long}
                className="grid h-10 place-items-center text-fine text-slate [@media(max-height:560px)]:h-9"
              >
                {day.short}
              </div>
            ))}
          </div>
          {weeks.map((week) => (
            <div role="row" key={toIsoDate(week[0])} className="grid grid-cols-7">
              {week.map((date) => {
                const iso = toIsoDate(date);
                const enabled = isIsoInRange(iso, minIso, maxIso);
                const selected = value === iso;
                const today = iso === todayIso;
                return (
                  <div
                    key={iso}
                    role="gridcell"
                    aria-selected={selected}
                    className="flex justify-center py-0.5"
                  >
                    <button
                      type="button"
                      data-date={iso}
                      disabled={!enabled}
                      tabIndex={iso === cursor ? 0 : -1}
                      aria-label={hebrewDayLabel(date)}
                      aria-current={today ? "date" : undefined}
                      onClick={() => choose(iso)}
                      className={dayClass({
                        selected,
                        today,
                        outside: date.getMonth() !== month.getMonth(),
                        enabled,
                      })}
                    >
                      {date.getDate()}
                    </button>
                  </div>
                );
              })}
            </div>
          ))}
        </div>
        {!required ? (
          <div className="mt-2 border-t border-hairline pt-2 text-center">
            <button
              type="button"
              onClick={() => {
                onChange("");
                closePicker();
              }}
              className="focus-ring inline-flex h-11 items-center justify-center rounded-pill px-4 text-copy font-medium text-brand-link hover:bg-brand-softer motion-safe:transition-colors"
            >
              {copy.datePicker.clear}
            </button>
          </div>
        ) : null}
      </div>
    </>
  );

  return (
    <div>
      <label className="block text-start">
        <span id={labelId} className="block text-fine font-medium text-slate">
          {label}
        </span>
        <button
          ref={fieldRef}
          id={fieldId}
          type="button"
          className={fieldClass}
          aria-haspopup="dialog"
          aria-expanded={open}
          aria-controls={open ? dialogId : undefined}
          aria-labelledby={display ? `${labelId} ${valueId}` : labelId}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          aria-required={required || undefined}
          onClick={openPicker}
        >
          <span id={display ? valueId : undefined} className="ltr-token">
            {display}
          </span>
        </button>
      </label>
      {hint ? (
        <p id={hintId} className="mt-2 flex items-center gap-2 text-fine text-slate">
          {hint}
        </p>
      ) : null}
      {error ? (
        <p
          id={errorId}
          role="alert"
          className="mt-2 flex items-center gap-1.5 text-fine font-medium text-alert-ink"
        >
          {error}
        </p>
      ) : null}
      <input type="hidden" name={name} value={value} required={required || undefined} />
      {open ? createPortal(popup, document.body) : null}
    </div>
  );
}

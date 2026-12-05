"use client";

import { useState } from "react";
import { formatAgorot, parseShekelsToAgorot } from "@/lib/money";
import { copy } from "@/lib/copy";

const MAX_AGOROT = 10_000_000;

export function AmountChips({
  values,
  selected,
  onSelect,
  includeOther = false,
  completeRemaining,
}: {
  values: number[];
  /** Agorot, or null when nothing is chosen yet. */
  selected: number | null;
  onSelect: (agorot: number | null) => void;
  includeOther?: boolean;
  /** Still owed on a product group gift. The envelope has no target, so it omits this. */
  completeRemaining?: number;
}) {
  const [custom, setCustom] = useState(false);
  const [typed, setTyped] = useState("");
  const completeChip =
    completeRemaining != null &&
    completeRemaining > 0 &&
    !values.includes(completeRemaining)
      ? completeRemaining
      : null;

  const pickChip = (agorot: number) => {
    setCustom(false);
    setTyped("");
    onSelect(agorot);
  };

  const applyTyped = (raw: string) => {
    const next = sanitizeShekelInput(raw);
    setTyped(next);
    const agorot = parseShekelsToAgorot(next);
    onSelect(agorot !== null && agorot > 0 && agorot <= MAX_AGOROT ? agorot : null);
  };

  const openCustom = () => {
    setCustom(true);
    applyTyped(typed);
  };

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap gap-2">
        {completeChip !== null && (
          <Chip
            active={!custom && selected === completeChip}
            onClick={() => pickChip(completeChip)}
          >
            <CompleteRest agorot={completeChip} />
          </Chip>
        )}
        {values.map((value) => (
          <Chip
            key={value}
            active={!custom && selected === value}
            onClick={() => pickChip(value)}
            ltr
          >
            {formatAgorot(value)}
          </Chip>
        ))}
        {includeOther && (
          <Chip active={custom} onClick={openCustom}>
            {copy.group.otherAmount}
          </Chip>
        )}
      </div>

      {custom && (
        // LTR so the shekel and the digits stay one amount.
        <div
          dir="ltr"
          className="flex h-14 items-center gap-2 rounded-tile border-2 border-brand-deep bg-paper px-4"
        >
          <span className="text-copy text-slate">₪</span>
          <input
            inputMode="decimal"
            autoFocus
            value={typed}
            onChange={(event) => applyTyped(event.target.value)}
            placeholder={copy.group.customAmountPlaceholder}
            aria-label={copy.group.otherAmount}
            className="min-w-0 flex-1 bg-transparent text-copy text-graphite outline-none placeholder:text-placeholder"
          />
        </div>
      )}
    </div>
  );
}

function sanitizeShekelInput(raw: string): string {
  let whole = "";
  let sep = "";
  let frac = "";
  for (const ch of raw) {
    if (ch >= "0" && ch <= "9") {
      if (!sep) {
        if (whole.length < 6) whole += ch;
      } else if (frac.length < 2) {
        frac += ch;
      }
    } else if ((ch === "." || ch === ",") && !sep && whole.length > 0) {
      sep = ch;
    }
  }
  return sep ? `${whole}${sep}${frac}` : whole;
}

function CompleteRest({ agorot }: { agorot: number }) {
  const [before, after = ""] = copy.group.completeRest("\u0001").split("\u0001");
  return (
    <>
      {before}
      <span className="ltr-token">{formatAgorot(agorot)}</span>
      {after}
    </>
  );
}

function Chip({
  active,
  ltr = false,
  onClick,
  children,
}: {
  active: boolean;
  ltr?: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={`press focus-ring flex h-11 items-center rounded-pill px-4 text-fine font-medium ${
        active
          ? "bg-brand-deep text-paper"
          : "border border-hairline-strong bg-paper text-charcoal"
      }`}
    >
      <span className={ltr ? "ltr-token" : undefined}>{children}</span>
    </button>
  );
}

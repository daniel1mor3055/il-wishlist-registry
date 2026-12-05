"use client";

import { useId, useState } from "react";
import { ItemImage } from "@/components/primitives/ItemImage";
import { Icon } from "@/components/ui/Sprite";
import { NEED_DEPARTMENTS, NEED_WHEN, NEEDS, copy, needLabel } from "@/lib/copy";
import type { Need, NeedsPage } from "@/lib/types";

/** Fewer than this many other needs show as rows straight away, not behind a toggle. */
const COLLAPSE_FROM = 3;

/** The add screen with no query (D66): each department's essentials, then its other needs. */
export function NeedsHome({
  needs,
  onOpen,
  onSearch,
}: {
  needs: NeedsPage;
  onOpen: (key: string) => void;
  onSearch: (query: string) => void;
}) {
  const headingId = useId();

  return (
    <div
      data-testid="needs-home"
      className="border-t border-hairline px-4 pb-6 pt-4 lg:px-7"
    >
      <h2 id={headingId} className="text-copy font-medium text-graphite">
        {copy.editor.add.needsHeading}
      </h2>
      <p data-testid="needs-progress" className="mt-1 text-fine text-slate">
        {copy.editor.add.needsProgress(needs.essentials.done, needs.essentials.total)}
        {needs.dueDate ? (
          <>
            {" · "}
            {copy.editor.add.needsDue}{" "}
            <span className="ltr-token">{formatDate(needs.dueDate)}</span>
          </>
        ) : null}
      </p>

      {needs.departments.map((dept) => {
        const essentials = dept.needs.filter((need) => need.essential);
        const others = dept.needs
          .filter((need) => !need.essential && !need.older && need.total > 0)
          .sort((a, b) => b.total - a.total);
        if (essentials.length === 0 && others.length === 0) return null;
        return (
          <section
            key={dept.key}
            aria-label={NEED_DEPARTMENTS[dept.key]}
            className="mt-5"
          >
            <h3 className="text-fine font-medium text-slate">
              {NEED_DEPARTMENTS[dept.key]}
            </h3>
            {essentials.length > 0 ? (
              <ul role="list" className="mt-2 grid gap-2 lg:grid-cols-2">
                {essentials.map((need) => (
                  <li key={need.key}>
                    <NeedRow need={need} onOpen={onOpen} onSearch={onSearch} />
                  </li>
                ))}
              </ul>
            ) : null}
            {others.length > 0 ? (
              <OtherNeeds
                department={dept.key}
                needs={others}
                collapsible={essentials.length > 0 && others.length >= COLLAPSE_FROM}
                onOpen={onOpen}
              />
            ) : null}
          </section>
        );
      })}
    </div>
  );
}

function OtherNeeds({
  department,
  needs,
  collapsible,
  onOpen,
}: {
  department: string;
  needs: Need[];
  collapsible: boolean;
  onOpen: (key: string) => void;
}) {
  const listId = useId();
  const [open, setOpen] = useState(!collapsible);
  const preview = needs.map((need) => needLabel(need.key)).join(", ");
  const faces = needs
    .map((need) => need.thumbnails[0])
    .filter(Boolean)
    .slice(0, 3);

  return (
    <div className="mt-2">
      {collapsible ? (
        <button
          type="button"
          data-testid="need-more"
          data-department={department}
          aria-expanded={open}
          aria-controls={listId}
          onClick={() => setOpen((value) => !value)}
          className="press focus-ring flex min-h-14 w-full items-center gap-3 rounded-tile border border-hairline bg-paper px-2.5 py-2 text-start hover:shadow-lift-sm motion-safe:transition"
        >
          <span
            className="flex shrink-0 -space-x-2.5 rtl:space-x-reverse"
            aria-hidden="true"
          >
            {faces.map((src) => (
              <span
                key={src}
                className="relative size-9 overflow-hidden rounded-full border-2 border-paper bg-snow"
              >
                <ItemImage src={src} alt="" category={null} title="" sizes="36px" />
              </span>
            ))}
          </span>
          <span className="min-w-0 flex-1">
            <span className="block text-copy font-medium text-graphite">
              {copy.editor.add.needsMoreKinds(needs.length)}
            </span>
            <span className="block truncate text-fine text-slate">{preview}</span>
          </span>
          <svg
            className={`size-5 shrink-0 text-slate motion-safe:transition-transform ${
              open ? "rotate-180" : ""
            }`}
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2.2"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <path d="M6 9l6 6 6-6" />
          </svg>
        </button>
      ) : null}
      {open ? (
        <ul
          id={listId}
          role="list"
          className={`grid gap-1 lg:grid-cols-2 ${collapsible ? "mt-1" : ""}`}
        >
          {needs.map((need) => (
            <li key={need.key}>
              <CompactNeed need={need} onOpen={onOpen} />
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}

function CompactNeed({ need, onOpen }: { need: Need; onOpen: (key: string) => void }) {
  const label = needLabel(need.key);
  return (
    <button
      type="button"
      data-testid="need-compact"
      data-need={need.key}
      onClick={() => onOpen(need.key)}
      className="press focus-ring flex min-h-14 w-full items-center gap-3 rounded-tile px-2.5 py-1.5 text-start hover:bg-snow motion-safe:transition-colors"
    >
      <span
        className="relative size-12 shrink-0 overflow-hidden rounded-tile bg-snow"
        aria-hidden="true"
      >
        {need.thumbnails[0] ? (
          <ItemImage
            src={need.thumbnails[0]}
            alt=""
            category={null}
            title={label}
            sizes="48px"
          />
        ) : null}
      </span>
      <span className="min-w-0 flex-1 truncate text-copy text-graphite">{label}</span>
      {need.onList ? (
        <span className="flex shrink-0 items-center gap-1 rounded-pill bg-brand-soft px-2 py-0.5 text-badge font-medium text-brand-deep">
          <Icon name="ic-check" className="size-3.5" />
          {copy.editor.add.needsOnList}
        </span>
      ) : null}
      <Icon name="ic-chev-end" className="size-4 shrink-0 text-slate" />
    </button>
  );
}

function NeedRow({
  need,
  onOpen,
  onSearch,
}: {
  need: Need;
  onOpen: (key: string) => void;
  onSearch: (query: string) => void;
}) {
  const label = needLabel(need.key);
  const empty = need.total === 0;
  return (
    <button
      type="button"
      data-testid="need-row"
      data-need={need.key}
      onClick={() => (empty ? onSearch(need.query || label) : onOpen(need.key))}
      className="press focus-ring flex min-h-[76px] w-full items-center gap-3 rounded-tile border border-hairline bg-paper p-2.5 text-start hover:shadow-lift-sm motion-safe:transition"
    >
      <span className="flex shrink-0 -space-x-3 rtl:space-x-reverse" aria-hidden="true">
        {empty ? (
          <span className="grid size-14 place-items-center rounded-tile bg-cloud text-slate">
            <Icon name="ic-search" className="size-6" />
          </span>
        ) : (
          need.thumbnails.map((src) => (
            <span
              key={src}
              className="relative size-14 overflow-hidden rounded-tile border-2 border-paper bg-snow"
            >
              <ItemImage src={src} alt="" category={null} title={label} sizes="56px" />
            </span>
          ))
        )}
      </span>
      <span className="min-w-0 flex-1">
        <span className="flex items-center gap-2">
          <span className="truncate text-copy font-medium text-graphite">{label}</span>
          {need.onList ? (
            <span className="flex shrink-0 items-center gap-1 rounded-pill bg-brand-soft px-2 py-0.5 text-badge font-medium text-brand-deep">
              <Icon name="ic-check" className="size-3.5" />
              {copy.editor.add.needsOnList}
            </span>
          ) : null}
        </span>
        <span className="mt-0.5 block text-fine text-slate">
          {empty ? copy.editor.add.needsEmpty : (NEEDS[need.key]?.why ?? "")}
        </span>
        <span className="mt-1 inline-block rounded-pill bg-cloud px-2 py-0.5 text-badge text-charcoal">
          {NEED_WHEN[need.when]}
        </span>
      </span>
      {!empty ? (
        <span className="ltr-token shrink-0 text-fine tabular-nums text-slate">
          {need.total.toLocaleString("en-US")}
        </span>
      ) : null}
    </button>
  );
}

function formatDate(iso: string): string {
  const [year, month, day] = iso.split("-");
  return `${day}.${month}.${year}`;
}

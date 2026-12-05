"use client";

import { useId } from "react";
import { ItemImage } from "@/components/primitives/ItemImage";
import { Icon } from "@/components/ui/Sprite";
import { NEED_DEPARTMENTS, NEED_WHEN, NEEDS, copy, needLabel } from "@/lib/copy";
import type { Need, NeedsPage } from "@/lib/types";

/** The add screen with no query (D66): essentials by department, then the rest. */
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
  const moreId = useId();
  const more = needs.departments
    .map((dept) => ({ key: dept.key, needs: dept.needs.filter((n) => !n.essential && n.total > 0) }))
    .filter((dept) => dept.needs.length > 0);

  return (
    <div data-testid="needs-home" className="border-t border-hairline px-4 pb-6 pt-4 lg:px-7">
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
        if (essentials.length === 0) return null;
        return (
          <section key={dept.key} aria-label={NEED_DEPARTMENTS[dept.key]} className="mt-5">
            <h3 className="text-fine font-medium text-slate">{NEED_DEPARTMENTS[dept.key]}</h3>
            <ul role="list" className="mt-2 grid gap-2 lg:grid-cols-2">
              {essentials.map((need) => (
                <li key={need.key}>
                  <NeedRow need={need} onOpen={onOpen} onSearch={onSearch} />
                </li>
              ))}
            </ul>
          </section>
        );
      })}

      {more.length > 0 ? (
        <section aria-labelledby={moreId} className="mt-7">
          <h3 id={moreId} className="text-copy font-medium text-graphite">
            {copy.editor.add.needsMore}
          </h3>
          {more.map((dept) => (
            <div key={dept.key} className="mt-3">
              <p className="text-fine text-slate">{NEED_DEPARTMENTS[dept.key]}</p>
              <div className="mt-1.5 flex flex-wrap gap-2">
                {dept.needs.map((need) => (
                  <button
                    key={need.key}
                    type="button"
                    data-testid="need-chip"
                    data-need={need.key}
                    onClick={() => onOpen(need.key)}
                    className="press focus-ring flex h-10 items-center gap-1.5 rounded-pill border border-hairline-strong bg-paper px-3.5 text-fine font-medium text-charcoal hover:bg-snow motion-safe:transition-colors"
                  >
                    {need.onList ? <Icon name="ic-check" className="size-4 text-brand-deep" /> : null}
                    <span>{needLabel(need.key)}</span>
                    <span className="ltr-token font-normal tabular-nums text-slate">
                      {need.total.toLocaleString("en-US")}
                    </span>
                  </button>
                ))}
              </div>
            </div>
          ))}
        </section>
      ) : null}
    </div>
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

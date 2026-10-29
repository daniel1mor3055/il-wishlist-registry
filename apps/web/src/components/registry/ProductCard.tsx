"use client";

import { useId } from "react";
import { Pill } from "@/components/primitives/Badges";
import { CountedPhrase } from "@/components/primitives/CountedPhrase";
import { ItemCardFace } from "@/components/primitives/ItemCardFace";
import { Meter } from "@/components/primitives/Meter";
import { Icon } from "@/components/ui/Sprite";
import { copy } from "@/lib/copy";
import { formatAgorot, fundedPercent, isFundedGroup, remainingAgorot } from "@/lib/money";
import type { PublicItem } from "@/lib/types";

function AmountPair({
  phrase,
  first,
  second,
}: {
  phrase: (a: string, b: string) => string;
  first: number;
  second: number;
}) {
  const [before, rest = ""] = phrase("\u0001", "\u0002").split("\u0001");
  const [between, after = ""] = rest.split("\u0002");
  return (
    <>
      <span className="whitespace-nowrap">
        {before}
        <span className="ltr-token">{formatAgorot(first)}</span>
      </span>{" "}
      <span className="whitespace-nowrap">
        {between.trim()} <span className="ltr-token">{formatAgorot(second)}</span>
        {after}
      </span>
    </>
  );
}

function GiftAffordance({ held, featured }: { held: boolean; featured: boolean }) {
  return (
    <span
      aria-hidden="true"
      className={`ms-auto grid place-items-center rounded-full ${
        held
          ? "bg-brand-deep text-paper"
          : "bg-sticker text-graphite group-hover:bg-brand-deep group-hover:text-paper motion-safe:transition-colors"
      } ${featured ? "size-11 lg:size-14" : "size-9"}`}
    >
      <Icon
        name={held ? "ic-check" : "ic-gift"}
        className={featured ? "size-5 lg:size-7" : "size-[18px]"}
      />
    </span>
  );
}

/**
 * A product tile. The whole tile is the button; the sticker circle is only an
 * affordance. `data-item-id` lets tools/shoot.mjs stage a hold race.
 */
export function ProductCard({
  item,
  onClick,
  featured = false,
  heldByYou = false,
  holdCount = 1,
}: {
  item: PublicItem;
  /** Optional so the card can be rendered statically from a server component. */
  onClick?: () => void;
  featured?: boolean;
  /** This guest still holds it. Other guests see `taken` (D35). */
  heldByYou?: boolean;
  /** Units this guest still holds. One keeps the original badge. */
  holdCount?: number;
}) {
  const held = heldByYou && item.claimState !== "purchased";
  const taken = item.claimState !== "available" && !held;
  const funded = isFundedGroup(item);
  const quiet = taken || funded;
  const remainingQty = item.quantityWanted - item.quantityClaimed;
  const showQty = item.quantityWanted > 1 && remainingQty > 0;
  const isGroup = item.groupGiftEnabled && item.targetAgorot !== null;
  const wide = featured && !isGroup;
  const progressId = useId();

  const layout = wide
    ? "grid w-full grid-cols-[148px_1fr] overflow-hidden rounded-sheet lg:grid-cols-[320px_1fr]"
    : isGroup
      ? "grid h-full w-full grid-cols-[148px_1fr] overflow-hidden rounded-tile lg:flex lg:flex-col"
      : "flex h-full w-full flex-col overflow-hidden rounded-tile";
  const skin = held
    ? "border border-brand-deep bg-paper shadow-lift-sm ring-2 ring-brand-deep"
    : quiet
      ? "border border-hairline bg-snow"
      : wide
        ? "border border-hairline bg-paper shadow-lift-sm hover:shadow-lift-md"
        : "border border-hairline bg-paper hover:shadow-lift-sm";
  const motion = quiet
    ? ""
    : wide
      ? "motion-safe:transition-colors"
      : "motion-safe:transition motion-safe:active:scale-[.98]";

  return (
    <button
      type="button"
      onClick={onClick}
      data-testid="item-card"
      data-kind={isGroup ? "group" : "product"}
      data-claim={item.claimState}
      data-funded={funded ? "true" : undefined}
      data-held-by-you={held ? "true" : undefined}
      data-item-id={item.id}
      className={`focus-ring group text-start ${layout} ${skin} ${motion}`}
    >
      <ItemCardFace
        imageUrl={item.imageUrl}
        alt={item.title}
        category={item.category}
        title={item.title}
        chainNameHe={item.chainNameHe}
        priceAgorot={item.priceAgorot}
        wide={wide}
        taken={taken}
        held={held}
        isGroup={isGroup}
        overlay={
          <>
            {held ? (
              <span className="absolute start-2 top-2 inline-flex h-6 items-center gap-1 rounded-[6px] bg-brand-deep px-2 text-badge font-medium text-paper">
                <Icon name="ic-heart" className="size-3.5 fill-current" />
                {holdCount > 1 ? (
                  <CountedPhrase text={copy.item.heldUnits} count={holdCount} />
                ) : (
                  copy.item.heldByYou
                )}
              </span>
            ) : taken ? (
              <span className="absolute start-2 top-2">
                <Pill tone="muted">
                  <Icon name="ic-lock" className="me-1 size-3.5" />
                  {item.claimState === "purchased" && item.quantityWanted > 1 ? (
                    <CountedPhrase
                      text={copy.item.purchasedUnits}
                      count={item.quantityClaimed}
                    />
                  ) : (
                    copy.item.taken
                  )}
                </Pill>
              </span>
            ) : funded ? (
              <span className="absolute start-2 top-2">
                <Pill tone="success">
                  <Icon name="ic-check" className="me-1 size-3.5" />
                  {copy.group.funded}
                </Pill>
              </span>
            ) : isGroup ? (
              <span className="absolute start-2 top-2">
                <Pill tone="primary">
                  <Icon name="ic-people" className="me-1 size-3.5" />
                  {copy.item.groupGiftBadge}
                </Pill>
              </span>
            ) : null}
            {showQty ? (
              <span className="absolute bottom-2 start-2">
                <Pill>
                  {copy.item.quantityRemaining(remainingQty, item.quantityWanted)}
                </Pill>
              </span>
            ) : null}
          </>
        }
        priceAside={
          !isGroup && !taken ? <GiftAffordance held={held} featured={wide} /> : null
        }
      />

      {isGroup && item.targetAgorot !== null ? (
        <span className="col-span-2 block border-t border-hairline px-3 pb-3.5 pt-3 lg:border-t-0 lg:pt-0">
          <Meter
            percent={fundedPercent(item.contributedAgorot, item.targetAgorot)}
            tone={funded ? "success" : "accent"}
            labelledBy={progressId}
          />
          <span
            id={progressId}
            className="mt-2.5 block text-[15px] font-semibold leading-5 text-graphite lg:text-fine"
          >
            {funded ? (
              <AmountPair
                phrase={copy.group.collectedOf}
                first={item.contributedAgorot}
                second={item.targetAgorot}
              />
            ) : (
              <AmountPair
                phrase={copy.group.remaining}
                first={remainingAgorot(item.contributedAgorot, item.targetAgorot)}
                second={item.targetAgorot}
              />
            )}
          </span>
          <span className="mt-1 flex items-center gap-1.5 text-badge text-slate">
            <Icon name="ic-people" className="size-3.5 text-brand-deep" />
            {copy.group.contributors(item.contributorCount)}
          </span>
        </span>
      ) : null}
    </button>
  );
}

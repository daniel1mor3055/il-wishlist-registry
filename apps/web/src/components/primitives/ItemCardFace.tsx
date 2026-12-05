"use client";

import type { ReactNode } from "react";
import { ShopChip } from "@/components/primitives/Badges";
import { ItemImage } from "@/components/primitives/ItemImage";
import { formatAgorot } from "@/lib/money";
import type { Category } from "@/lib/types";

/** Guest registry columns. Add-item results size their own grid. */
export const itemCardGridClass = "grid-cols-2 gap-3 lg:grid-cols-5 lg:gap-5";

function TilePrice({
  agorot,
  muted,
  featured,
}: {
  agorot: number;
  muted: boolean;
  featured: boolean;
}) {
  return (
    <span
      className={`ltr-token font-medium ${muted ? "text-slate" : "text-graphite"} ${
        featured ? "text-lg lg:text-[28px]" : "text-lg"
      }`}
    >
      {formatAgorot(agorot)}
    </span>
  );
}

function PriceBlock({
  priceAgorot,
  compareAtAgorot,
  muted,
  featured,
}: {
  priceAgorot: number;
  compareAtAgorot: number | null;
  muted: boolean;
  featured: boolean;
}) {
  const price = <TilePrice agorot={priceAgorot} muted={muted} featured={featured} />;
  if (compareAtAgorot === null || compareAtAgorot <= priceAgorot) return price;
  return (
    <span className="flex min-w-0 flex-wrap items-baseline gap-x-2">
      {price}
      <span className="ltr-token text-fine text-slate line-through">
        {formatAgorot(compareAtAgorot)}
      </span>
    </span>
  );
}

/** Image, store chip, title, and price shared by the guest tile and add-item results. */
export function ItemCardFace({
  imageUrl,
  alt,
  category,
  title,
  chainNameHe,
  priceAgorot,
  compareAtAgorot = null,
  wide = false,
  taken = false,
  held = false,
  isGroup = false,
  fill = false,
  overlay = null,
  priceAside = null,
  footer = null,
}: {
  imageUrl: string | null;
  alt: string;
  category: Category | null;
  title: string;
  chainNameHe: string | null;
  priceAgorot: number | null;
  compareAtAgorot?: number | null;
  wide?: boolean;
  taken?: boolean;
  held?: boolean;
  isGroup?: boolean;
  fill?: boolean;
  overlay?: ReactNode;
  priceAside?: ReactNode;
  footer?: ReactNode;
}) {
  const frame = isGroup
    ? "border-e lg:border-b lg:border-e-0"
    : wide
      ? "border-e"
      : "border-b";
  const well = taken ? "bg-cloud" : held ? "bg-brand-softer" : wide ? "bg-snow" : "";

  return (
    <>
      <span
        className={`relative block aspect-square border-hairline ${frame} ${well} ${wide ? "lg:aspect-[4/5]" : ""}`}
      >
        <span
          className={`absolute ${wide ? "inset-3 lg:inset-6" : "inset-3"} ${taken ? "opacity-40" : ""} ${
            held ? "mix-blend-multiply" : ""
          } ${
            !taken && !held
              ? "motion-safe:transition-transform motion-safe:duration-100 motion-safe:group-hover:scale-[1.03]"
              : ""
          }`}
        >
          <ItemImage
            src={imageUrl}
            alt={alt}
            category={category}
            title={title}
            grayscale={taken}
            sizes={
              wide
                ? "(max-width: 1024px) 148px, 320px"
                : isGroup
                  ? "(max-width: 1024px) 148px, 240px"
                  : "(max-width: 1024px) 45vw, 240px"
            }
          />
        </span>
        {overlay}
      </span>

      <span
        className={
          wide
            ? "flex min-w-0 flex-col justify-center gap-2 p-4 lg:gap-3 lg:p-8"
            : `flex min-w-0 flex-col gap-1 p-3 ${fill ? "flex-1" : "lg:flex-1"}`
        }
      >
        <span
          className={
            wide
              ? `clamp-2 text-[15px] font-medium leading-5 lg:text-title ${taken ? "text-slate" : "text-charcoal"}`
              : `clamp-2 min-h-10 text-[15px] leading-5 ${taken ? "text-slate" : "text-charcoal"}`
          }
          data-testid="card-title"
        >
          {title}
        </span>
        {chainNameHe ? <ShopChip name={chainNameHe} /> : null}
        {isGroup && priceAgorot !== null ? (
          <span className="mt-auto self-start pt-1">
            <PriceBlock
              priceAgorot={priceAgorot}
              compareAtAgorot={compareAtAgorot}
              muted={taken}
              featured={false}
            />
          </span>
        ) : null}
        {!isGroup ? (
          <span
            className={`flex items-center justify-between ${wide ? "mt-2 lg:mt-4" : "mt-auto pt-1"}`}
          >
            {priceAgorot !== null ? (
              <PriceBlock
                priceAgorot={priceAgorot}
                compareAtAgorot={compareAtAgorot}
                muted={taken}
                featured={wide}
              />
            ) : (
              <span />
            )}
            {priceAside}
          </span>
        ) : null}
        {footer}
      </span>
    </>
  );
}

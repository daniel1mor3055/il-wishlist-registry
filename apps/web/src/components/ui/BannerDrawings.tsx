type Drawing = "baby-pacifier" | "baby-rattle" | "baby-star" | "baby-teddy";

const VIEW_BOX: Record<Drawing, string> = {
  "baby-pacifier": "0 0 132 96",
  "baby-rattle": "0 0 152 84",
  "baby-star": "0 0 100 100",
  "baby-teddy": "0 0 120 112",
};

type Slot = { drawing: Drawing; className: string };

// Row thresholds include the row gap, which callers cancel with a negative start margin so titles wrap as before.
const ROW: Slot[] = [
  {
    drawing: "baby-teddy",
    className:
      "end-1 top-[33%] w-11 -rotate-6 max-lg:@min-[72px]:block lg:end-2 lg:top-[40%] lg:w-[68px] lg:@min-[124px]:block",
  },
  {
    drawing: "baby-star",
    className:
      "end-[62px] top-[20%] w-[18px] rotate-12 max-lg:@min-[104px]:block lg:end-[112px] lg:top-[18%] lg:w-[26px] lg:@min-[186px]:block",
  },
  {
    drawing: "baby-rattle",
    className:
      "end-[52px] top-[78%] w-[52px] -rotate-6 max-lg:@min-[128px]:block lg:end-[140px] lg:top-[70%] lg:w-[84px] lg:@min-[272px]:block",
  },
  {
    drawing: "baby-pacifier",
    className: "end-[260px] top-[34%] w-12 rotate-6 lg:@min-[356px]:block",
  },
  {
    drawing: "baby-star",
    className: "end-[344px] top-[70%] w-[18px] -rotate-12 lg:@min-[410px]:block",
  },
];

const PHOTO: Slot[] = [
  {
    drawing: "baby-teddy",
    className:
      "end-[calc(100%+12px)] top-[14%] w-11 -rotate-6 min-[360px]:max-lg:block lg:end-[calc(100%+40px)] lg:top-[72%] lg:w-16 lg:block",
  },
  {
    drawing: "baby-star",
    className:
      "end-[calc(100%+36px)] top-[66%] w-[18px] rotate-12 min-[360px]:max-lg:block lg:start-[22%] lg:end-auto lg:top-[-40px] lg:w-6 lg:translate-y-0 lg:block",
  },
  {
    drawing: "baby-pacifier",
    className:
      "start-[calc(100%+16px)] top-[42%] w-10 rotate-6 min-[360px]:max-lg:block xl:start-auto xl:end-[calc(100%+40px)] xl:top-[14%] xl:w-11 xl:block",
  },
  {
    drawing: "baby-rattle",
    className:
      "start-[30%] top-[calc(100%+8px)] w-[60px] -rotate-6 lg:translate-y-0 lg:block",
  },
  {
    drawing: "baby-star",
    className: "end-[calc(100%+120px)] top-[46%] w-[18px] -rotate-12 xl:block",
  },
];

const slotBase = "absolute hidden -translate-y-1/2 opacity-[.22]";

function Slots({ slots }: { slots: Slot[] }) {
  return slots.map((slot, index) => (
    <svg
      key={index}
      data-drawing={slot.drawing}
      viewBox={VIEW_BOX[slot.drawing]}
      className={`${slotBase} ${slot.className}`}
    >
      <use href={`#${slot.drawing}`} />
    </svg>
  ));
}

export function BannerDrawings({
  layout,
  className = "",
}: {
  layout: "row" | "photo";
  className?: string;
}) {
  if (layout === "photo") {
    return (
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 fill-paper">
        <Slots slots={PHOTO} />
      </div>
    );
  }
  return (
    <div
      aria-hidden="true"
      className={`pointer-events-none relative -my-4 min-w-0 flex-1 self-stretch fill-paper [container-type:size] lg:mb-0 lg:-mt-6 ${className}`}
    >
      <div className="absolute inset-0 mx-auto max-w-[128px] lg:max-w-[410px]">
        <Slots slots={ROW} />
      </div>
    </div>
  );
}

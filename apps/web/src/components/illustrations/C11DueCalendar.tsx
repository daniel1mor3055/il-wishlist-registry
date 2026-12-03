export function C11DueCalendar() {
  return (
    <div
      aria-hidden="true"
      className="pastel-field relative grid place-items-center overflow-hidden px-6 py-5 lg:py-10"
    >
      <div className="pointer-events-none absolute inset-0 fill-paper">
        <svg className="absolute -bottom-10 -start-12 w-36 opacity-55 lg:w-52">
          <use href="#baby-rattle" />
        </svg>
        <svg className="absolute -top-6 -end-10 w-32 opacity-45 lg:top-6 lg:w-44">
          <use href="#baby-teddy" />
        </svg>
        <svg className="absolute top-5 start-6 w-6 opacity-70 lg:bottom-10 lg:end-8 lg:start-auto lg:top-auto lg:w-8">
          <use href="#baby-star" />
        </svg>
      </div>
      <svg viewBox="0 0 120 120" className="relative size-28 lg:size-44">
        <circle cx="60" cy="64" r="48" className="fill-paper" />
        <g transform="rotate(-8 60 70)">
          <rect
            x="46"
            y="34"
            width="8"
            height="16"
            rx="4"
            className="fill-pastel-1 stroke-brand-deep"
            strokeWidth="3"
            strokeLinejoin="round"
          />
          <rect
            x="66"
            y="34"
            width="8"
            height="16"
            rx="4"
            className="fill-pastel-1 stroke-brand-deep"
            strokeWidth="3"
            strokeLinejoin="round"
          />
          <rect
            x="36"
            y="44"
            width="48"
            height="52"
            rx="7"
            className="fill-pastel-1 stroke-brand-deep"
            strokeWidth="3"
            strokeLinejoin="round"
          />
          <path
            d="M43.5 47h33a4.5 4.5 0 0 1 4.5 4.5V58h-42v-6.5a4.5 4.5 0 0 1 4.5-4.5z"
            className="fill-sticker"
          />
          <path
            d="M41 58h38"
            fill="none"
            className="stroke-brand-deep"
            strokeWidth="3"
          />
          <circle cx="48" cy="70" r="2.1" className="fill-brand-deep opacity-40" />
          <circle cx="60" cy="70" r="2.1" className="fill-brand-deep opacity-40" />
          <circle cx="72" cy="70" r="2.1" className="fill-brand-deep opacity-40" />
          <circle cx="48" cy="79" r="2.1" className="fill-brand-deep opacity-40" />
          <circle cx="72" cy="79" r="2.1" className="fill-brand-deep opacity-40" />
          <circle cx="48" cy="88" r="2.1" className="fill-brand-deep opacity-40" />
          <circle cx="60" cy="88" r="2.1" className="fill-brand-deep opacity-40" />
          <circle cx="72" cy="88" r="2.1" className="fill-brand-deep opacity-40" />
          <g transform="translate(60 79) scale(0.5) translate(-60 -71)">
            <path
              d="M60 80s-10-6-10-12.4c0-3.4 2.4-5.6 5.1-5.6 2.2 0 3.9 1.3 4.9 3 1-1.7 2.7-3 4.9-3 2.7 0 5.1 2.2 5.1 5.6C70 74 60 80 60 80z"
              className="fill-sticker stroke-brand-deep"
              strokeWidth="4.8"
              strokeLinejoin="round"
            />
          </g>
        </g>
      </svg>
    </div>
  );
}

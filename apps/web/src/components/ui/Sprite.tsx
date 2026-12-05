export type IconName =
  | "ic-calendar"
  | "ic-chat"
  | "ic-check"
  | "ic-chev-end"
  | "ic-chev-start"
  | "ic-close"
  | "ic-copy"
  | "ic-down"
  | "ic-external"
  | "ic-eye"
  | "ic-eye-off"
  | "ic-gear"
  | "ic-gift"
  | "ic-heart"
  | "ic-home"
  | "ic-house"
  | "ic-image"
  | "ic-link"
  | "ic-list"
  | "ic-lock"
  | "ic-minus"
  | "ic-palette"
  | "ic-people"
  | "ic-phone"
  | "ic-photo"
  | "ic-pin"
  | "ic-plus"
  | "ic-search"
  | "ic-share"
  | "ic-store"
  | "ic-tag"
  | "ic-trash"
  | "ic-unlock"
  | "baby-bottle"
  | "baby-onesie"
  | "baby-pacifier"
  | "baby-rattle"
  | "baby-star"
  | "baby-teddy"
  | "sh-burst"
  | "wave";

export function Sprite() {
  return (
    <svg width="0" height="0" className="absolute" aria-hidden="true" focusable="false">
      <defs>
        <symbol
          id="ic-calendar"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <rect x="3.5" y="5" width="17" height="15.5" rx="2.5" />
          <path d="M3.5 10h17M8 3v4M16 3v4" />
        </symbol>
        <symbol
          id="ic-chat"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M20 11.5a8 8 0 0 1-11.8 7L4 20l1.4-4A8 8 0 1 1 20 11.5z" />
        </symbol>
        <symbol
          id="ic-check"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.6"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M5 12.5l4.2 4.2L19 7" />
        </symbol>
        <symbol
          id="ic-chev-end"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M14.5 6l-6 6 6 6" />
        </symbol>
        <symbol
          id="ic-chev-start"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M9.5 6l6 6-6 6" />
        </symbol>
        <symbol
          id="ic-close"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.2"
          strokeLinecap="round"
        >
          <path d="M6 6l12 12M18 6L6 18" />
        </symbol>
        <symbol
          id="ic-copy"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <rect x="8" y="8" width="12" height="12" rx="2" />
          <path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3" />
        </symbol>
        <symbol
          id="ic-down"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M12 5v14M6 13l6 6 6-6" />
        </symbol>
        <symbol
          id="ic-external"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M14 4h6v6M20 4l-9 9" />
          <path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5" />
        </symbol>
        <symbol
          id="ic-eye"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z" />
          <circle cx="12" cy="12" r="3" />
        </symbol>
        <symbol
          id="ic-eye-off"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M10.6 5.6A9.6 9.6 0 0 1 12 5.5c6 0 9.5 6.5 9.5 6.5a17 17 0 0 1-2.6 3.4M6.6 6.6C3.9 8.4 2.5 12 2.5 12S6 18.5 12 18.5a9 9 0 0 0 4.6-1.2" />
          <path d="M3.5 3.5l17 17" />
        </symbol>
        <symbol
          id="ic-gear"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <circle cx="12" cy="12" r="3" />
          <path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z" />
        </symbol>
        <symbol
          id="ic-gift"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <rect x="3.5" y="8.5" width="17" height="4" rx="1" />
          <path d="M5 12.5V20a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-7.5M12 8.5V21" />
          <path d="M12 8.5S10.6 4 8.2 4a2.2 2.2 0 0 0 0 4.5H12zm0 0s1.4-4.5 3.8-4.5a2.2 2.2 0 0 1 0 4.5H12z" />
        </symbol>
        <symbol id="ic-heart" viewBox="0 0 24 24">
          <path d="M12 20.6s-7.4-4.5-9.4-9C1.1 8.1 3.2 4.4 6.7 4.4c2.1 0 3.5 1.1 4.3 2.5h2c.8-1.4 2.2-2.5 4.3-2.5 3.5 0 5.6 3.7 4.1 7.2-2 4.5-9.4 9-9.4 9z" />
        </symbol>
        <symbol
          id="ic-home"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M3.5 11L12 4l8.5 7" />
          <path d="M5.5 9.5V20h13V9.5" />
          <path d="M10 20v-5a2 2 0 0 1 4 0v5" />
        </symbol>
        <symbol
          id="ic-house"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M4 11l8-6.5 8 6.5" />
          <path d="M6 9.5V19a1 1 0 0 0 1 1h10a1 1 0 0 0 1-1V9.5" />
          <path d="M10 20v-5h4v5" />
        </symbol>
        <symbol
          id="ic-image"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <rect x="3.5" y="4.5" width="17" height="15" rx="2.5" />
          <circle cx="9" cy="10" r="1.8" />
          <path d="M20.5 16l-5-5-8.5 8.5" />
        </symbol>
        <symbol
          id="ic-link"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M10 14a4.5 4.5 0 0 0 6.4 0l3-3a4.5 4.5 0 0 0-6.4-6.4l-1 1" />
          <path d="M14 10a4.5 4.5 0 0 0-6.4 0l-3 3a4.5 4.5 0 0 0 6.4 6.4l1-1" />
        </symbol>
        <symbol
          id="ic-list"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M9.5 6.5H20M9.5 12H20M9.5 17.5H20" />
          <circle cx="4.8" cy="6.5" r="1.3" />
          <circle cx="4.8" cy="12" r="1.3" />
          <circle cx="4.8" cy="17.5" r="1.3" />
        </symbol>
        <symbol
          id="ic-lock"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <rect x="5" y="10.5" width="14" height="10" rx="2" />
          <path d="M8 10.5V8a4 4 0 0 1 8 0v2.5" />
        </symbol>
        <symbol
          id="ic-minus"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.4"
          strokeLinecap="round"
        >
          <path d="M5 12h14" />
        </symbol>
        <symbol
          id="ic-palette"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M12 3.5a8.5 8.5 0 1 0 0 17c1.4 0 2-1 2-2 0-1.5-1.2-1.7-1.2-3 0-1 .8-1.7 1.9-1.7H17a3.5 3.5 0 0 0 3.5-3.5c0-3.8-3.8-6.8-8.5-6.8z" />
          <circle cx="7.8" cy="11" r="1.1" />
          <circle cx="10.5" cy="7.5" r="1.1" />
          <circle cx="14.8" cy="7.8" r="1.1" />
        </symbol>
        <symbol
          id="ic-people"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <circle cx="9" cy="8" r="3.2" />
          <path d="M3 19.5c.6-3.3 3-5 6-5s5.4 1.7 6 5" />
          <circle cx="17" cy="9" r="2.4" />
          <path d="M16.5 14.6c2.4.2 4 1.6 4.5 4.4" />
        </symbol>
        <symbol
          id="ic-phone"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <rect x="6.5" y="2.5" width="11" height="19" rx="2.5" />
          <path d="M10.5 18.5h3" />
        </symbol>
        <symbol
          id="ic-photo"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <rect x="3.5" y="5" width="17" height="14" rx="2.5" />
          <circle cx="9" cy="10" r="1.8" />
          <path d="M20.5 16l-5-5-8.5 8" />
        </symbol>
        <symbol
          id="ic-pin"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11z" />
          <circle cx="12" cy="10" r="2.4" />
        </symbol>
        <symbol
          id="ic-plus"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.4"
          strokeLinecap="round"
        >
          <path d="M12 5v14M5 12h14" />
        </symbol>
        <symbol
          id="ic-search"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
        >
          <circle cx="11" cy="11" r="6.5" />
          <path d="M16 16l4.5 4.5" />
        </symbol>
        <symbol
          id="ic-share"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <circle cx="18" cy="5" r="2.6" />
          <circle cx="6" cy="12" r="2.6" />
          <circle cx="18" cy="19" r="2.6" />
          <path d="M8.3 10.8l7.4-4.4M8.3 13.2l7.4 4.4" />
        </symbol>
        <symbol
          id="ic-store"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M4 10v9a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-9" />
          <path d="M3 10l2-6h14l2 6a3 3 0 0 1-6 0 3 3 0 0 1-6 0 3 3 0 0 1-6 0z" />
          <path d="M10 20v-5h4v5" />
        </symbol>
        <symbol
          id="ic-tag"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M3 12V4h8l9.5 9.5-8 8z" />
          <circle cx="7.5" cy="8.5" r="1.4" />
        </symbol>
        <symbol
          id="ic-trash"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M4 7h16M10 11v6M14 11v6M6 7l1 12a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-12M9 7V4h6v3" />
        </symbol>
        <symbol
          id="ic-unlock"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <rect x="5" y="10.5" width="14" height="10" rx="2" />
          <path d="M8 10.5V8a4 4 0 0 1 7.6-1.8" />
        </symbol>
        <symbol id="baby-bottle" viewBox="0 0 76 128">
          <path d="M27 17A11 12 0 1 1 49 17A11 12 0 1 1 27 17ZM19 24H57A6 6 0 0 1 63 30V34A6 6 0 0 1 57 40H19A6 6 0 0 1 13 34V30A6 6 0 0 1 19 24ZM33 32H43A14 14 0 0 1 57 46V108A14 14 0 0 1 43 122H33A14 14 0 0 1 19 108V46A14 14 0 0 1 33 32ZM32 56A4 4 0 0 0 28 60A4 4 0 0 0 32 64H44A4 4 0 0 0 48 60A4 4 0 0 0 44 56H32ZM32 74A4 4 0 0 0 28 78A4 4 0 0 0 32 82H44A4 4 0 0 0 48 78A4 4 0 0 0 44 74H32ZM32 92A4 4 0 0 0 28 96A4 4 0 0 0 32 100H44A4 4 0 0 0 48 96A4 4 0 0 0 44 92H32Z" />
        </symbol>
        <symbol id="baby-onesie" viewBox="0 0 104 120">
          <path
            fillRule="evenodd"
            d="M34 22C26 22 20 30 22 40L8 48C2 52 2 64 10 66L24 62V96C24 108 38 114 52 114C66 114 80 108 80 96V62L94 66C102 64 102 52 96 48L82 40C84 30 78 22 70 22C62 22 56 32 52 36C48 32 42 22 34 22ZM38.5 86A3.5 3.5 0 1 1 45.5 86A3.5 3.5 0 1 1 38.5 86ZM48.5 88A3.5 3.5 0 1 1 55.5 88A3.5 3.5 0 1 1 48.5 88ZM58.5 86A3.5 3.5 0 1 1 65.5 86A3.5 3.5 0 1 1 58.5 86Z"
          />
        </symbol>
        <symbol id="baby-pacifier" viewBox="0 0 132 96">
          <path d="M8 48A24 24 0 1 1 56 48A24 24 0 1 1 8 48ZM20 48A12 12 0 1 0 44 48A12 12 0 1 0 20 48ZM48 48A28 36 0 1 1 104 48A28 36 0 1 1 48 48ZM94 40C104 32 120 34 124 48C120 62 104 64 94 56C86 52 86 44 94 40Z" />
        </symbol>
        <symbol id="baby-rattle" viewBox="0 0 152 84">
          <path d="M6 42A32 32 0 1 1 70 42A32 32 0 1 1 6 42ZM24 34A6 6 0 1 0 36 34A6 6 0 1 0 24 34ZM40 34A6 6 0 1 0 52 34A6 6 0 1 0 40 34ZM32 48A6 6 0 1 0 44 48A6 6 0 1 0 32 48ZM64 36H106A6 6 0 0 1 112 42A6 6 0 0 1 106 48H64A6 6 0 0 1 58 42A6 6 0 0 1 64 36ZM104 42A20 20 0 1 1 144 42A20 20 0 1 1 104 42ZM120 42A8 8 0 1 0 136 42A8 8 0 1 0 120 42Z" />
        </symbol>
        <symbol id="baby-star" viewBox="0 0 100 100">
          <path d="M47.4 12.5Q50 6 52.6 12.5L60.3 32.1Q61.8 35.8 65.8 36.1L86.8 37.4Q93.8 37.8 88.4 42.2L72.1 55.6Q69 58.2 70 62.1L75.3 82.4Q77 89.2 71.1 85.5L53.4 74.2Q50 72 46.6 74.2L28.9 85.5Q23 89.2 24.7 82.4L30 62.1Q31 58.2 27.9 55.6L11.7 42.2Q6.3 37.8 13.2 37.4L34.3 36.1Q38.2 35.8 39.7 32.1Z" />
        </symbol>
        <symbol id="baby-teddy" viewBox="0 0 120 112">
          <path d="M24 66A36 36 0 1 1 96 66A36 36 0 1 1 24 66ZM14 34A18 18 0 1 1 50 34A18 18 0 1 1 14 34ZM70 34A18 18 0 1 1 106 34A18 18 0 1 1 70 34ZM21 28A7 7 0 1 0 35 28A7 7 0 1 0 21 28ZM85 28A7 7 0 1 0 99 28A7 7 0 1 0 85 28ZM45 79A15 11 0 1 0 75 79A15 11 0 1 0 45 79ZM55.5 82A4.5 4.5 0 1 1 64.5 82A4.5 4.5 0 1 1 55.5 82Z" />
        </symbol>
        <symbol id="sh-burst" viewBox="0 0 100 100">
          <path d="M50.0 8.0A10.5 10.5 0 0 1 68.2 12.2A10.5 10.5 0 0 1 82.8 23.8A10.5 10.5 0 0 1 90.9 40.7A10.5 10.5 0 0 1 90.9 59.3A10.5 10.5 0 0 1 82.8 76.2A10.5 10.5 0 0 1 68.2 87.8A10.5 10.5 0 0 1 50.0 92.0A10.5 10.5 0 0 1 31.8 87.8A10.5 10.5 0 0 1 17.2 76.2A10.5 10.5 0 0 1 9.1 59.3A10.5 10.5 0 0 1 9.1 40.7A10.5 10.5 0 0 1 17.2 23.8A10.5 10.5 0 0 1 31.8 12.2A10.5 10.5 0 0 1 50.0 8.0Z" />
        </symbol>
        <symbol id="wave" viewBox="0 0 1632 160" preserveAspectRatio="none">
          <path
            transform="translate(0 -4423)"
            d="m0 4423.20703c226.015625 115.91406 542.398437 167.99479 949.148437 156.24219 315.351563-12.4349 542.968753-38.20478 682.851563-77.30966v80.86044h-1632z"
          />
        </symbol>
      </defs>
    </svg>
  );
}

export function Icon({ name, className }: { name: IconName; className?: string }) {
  return (
    <svg aria-hidden="true" focusable="false" className={className}>
      <use href={`#${name}`} />
    </svg>
  );
}

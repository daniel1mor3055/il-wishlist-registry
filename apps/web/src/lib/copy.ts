/**
 * The single Hebrew copy table.
 *
 * Strings do not live inline in components, for two reasons. PRD section 8 has
 * to be checkable line by line against the spec, and the API returns error
 * codes rather than Hebrew so the web owns every user-facing word.
 *
 * Keys are grouped by the PRD screen or state they belong to.
 */

import type { Category } from "./types";

export const CATEGORY_LABELS: Record<Category, string> = {
  linens: "לינה",
  feeding: "האכלה",
  mobility: "ניידות",
  bath: "רחצה והחתלה",
  clothing: "ביגוד",
  toys: "צעצועים",
  other: "אחר",
};

/** PRD G2 filter chips. */
export const FILTERS = [
  { id: "all", label: "הכול" },
  { id: "missing", label: "מה שעוד חסר" },
  { id: "under100", label: "עד ₪100" },
  { id: "100to300", label: "₪100–₪300" },
  { id: "over300", label: "מעל ₪300" },
  { id: "group", label: "מתנות משותפות" },
  { id: "cash", label: "שי" },
] as const;

export type FilterId = (typeof FILTERS)[number]["id"];

/** Catalog departments (D66). Keys come from the API taxonomy. */
export const NEED_DEPARTMENTS: Record<string, string> = {
  on_the_go: "בדרכים",
  sleep: "שינה וחדר התינוק",
  bedding: "מצעים וטקסטיל",
  feeding: "האכלה והנקה",
  soothing: "מוצצים ונשכנים",
  bath: "רחצה, החתלה וטיפוח",
  play: "משחק והתפתחות",
  clothing: "ביגוד",
  safety: "בטיחות בבית",
};

export const NEED_WHEN: Record<string, string> = {
  day_one: "מהיום הראשון",
  early: "בחודשים הראשונים",
  later: "בהמשך",
};

export const PRICE_BANDS: Record<string, string> = {
  low: "חסכוני",
  mid: "בינוני",
  high: "פרימיום",
};

/** One label per subcategory; `why` only where the needs home shows a full row. */
export const NEEDS: Record<string, { label: string; why?: string }> = {
  strollers: { label: "עגלות תינוק", why: "עגלה משולבת מתאימה מהלידה ועד גיל שלוש בערך" },
  light_strollers: { label: "טיולונים", why: "קלים ומתקפלים, לנסיעות ולסידורים" },
  twin_strollers: { label: "עגלות תאומים ואחים", why: "שני מושבים על שלדה אחת" },
  infant_car_seats: { label: "סלקלים", why: "חובה כדי לצאת מבית החולים ברכב" },
  car_seats: { label: "כיסאות בטיחות", why: "אחרי הסלקל, בערך מגיל שנה" },
  boosters: { label: "בוסטרים לרכב" },
  carriers: { label: "מנשאים", why: "ידיים חופשיות והתינוק צמוד" },
  diaper_bags: { label: "תיקי החתלה", why: "כל מה שצריך ליציאה, במקום אחד" },
  stroller_accessories: { label: "אביזרים לעגלה", why: "כיסוי גשם, ריפודית, מחזיק כוס" },
  car_accessories: { label: "אביזרים לרכב", why: "מראה, צילונית ומגן למושב" },
  bassinets: { label: "עריסות ולולים", why: "התינוק ישן לידכם בחודשים הראשונים" },
  cribs: { label: "מיטות תינוק", why: "המיטה שאחרי העריסה" },
  mattresses: { label: "מזרנים", why: "מזרן נפרד לעריסה ולמיטה" },
  changing_dressers: { label: "שידות החתלה", why: "החתלה בגובה נוח ומקום לבגדים" },
  wardrobes: { label: "ארונות", why: "מקום לבגדים הקטנים" },
  nursing_chairs: { label: "כורסאות הנקה", why: "נוחות בהנקות הלילה" },
  monitors: { label: "מוניטורים", why: "לשמוע ולראות כשאתם בחדר אחר" },
  night_lights: { label: "מנורות לילה", why: "אור רך להאכלות בלילה" },
  mobiles: { label: "מובייל", why: "משהו להסתכל עליו מהמיטה" },
  nursery_sets: { label: "חדרי תינוק", why: "מיטה, שידה וארון בסגנון אחד" },
  room_decor: { label: "אחסון ועיצוב החדר", why: "סלים, מדפים ושטיחים לחדר" },
  toddler_beds: { label: "מיטות מעבר" },
  kids_furniture: { label: "ריהוט לילדים" },
  sheets: { label: "סדינים", why: "כמה לכל מיטה, כי מחליפים הרבה" },
  bedding_sets: { label: "סטים למיטה ולעריסה", why: "מצעים תואמים במארז אחד" },
  blankets: { label: "שמיכות", why: "אחת קלה ואחת לחורף" },
  swaddles: { label: "עטיפה ושקי שינה", why: "עוזרים לתינוק להירגע ולישון" },
  muslins: { label: "חיתולי טטרה ובד", why: "לכתף, להנקה ולכיסוי. אף פעם לא מספיק" },
  bumpers: { label: "מגני ראש ונחשושים", why: "מרפדים את דפנות המיטה" },
  pillows: { label: "כריות", why: "כריות לתינוק ולמיטה" },
  baby_nests: { label: "בייבי נסט", why: "מקום רך ותחום לשכיבה" },
  bottles: { label: "בקבוקים ופטמות", why: "גם כשמניקים, בשביל חלב שאוב" },
  bottle_accessories: { label: "אביזרים לבקבוקים", why: "פטמות, מברשות ומייבש" },
  sterilizers: {
    label: "סטריליזטורים ומחממים",
    why: "בקבוקים נקיים וחלב בטמפרטורה הנכונה",
  },
  high_chairs: { label: "כיסאות אוכל", why: "מהמוצקים הראשונים, בערך מחצי שנה" },
  tableware: { label: "כלי אוכל", why: "צלחות, קערות וכפיות ראשונות" },
  bibs: { label: "סינרים", why: "שומרים על הבגדים בארוחה" },
  sippy_cups: { label: "כוסות אימון ובקבוקי שתייה", why: "מעבר מבקבוק לכוס" },
  food_prep: { label: "הכנת מזון", why: "מכינים מחית בבית" },
  food_storage: { label: "תרמוסים ואחסון", why: "לשמור ולקחת אוכל ומים" },
  breast_pumps: { label: "משאבות הנקה", why: "לשאוב ולאחסן, כדי שגם אחרים יוכלו להאכיל" },
  nursing_pillows: { label: "כריות הנקה", why: "תמיכה לגב ולידיים בהנקה" },
  nursing_wear: { label: "חזיות ואביזרי הנקה", why: "חזיות, רפידות וכיסוי הנקה" },
  mom_care: { label: "טיפוח לאמא", why: "קרמים וטיפוח אחרי הלידה" },
  pacifiers: { label: "מוצצים", why: "כדאי כמה, בגדלים לפי גיל" },
  pacifier_accessories: {
    label: "מחזיקים וקופסאות מוצץ",
    why: "שהמוצץ לא ייפול ולא ילך לאיבוד",
  },
  teethers: { label: "נשכנים", why: "מקלים כשהשיניים בוקעות" },
  bathtubs: { label: "אמבטיות ומעמדים", why: "אמבטיה בגודל של תינוק" },
  bath_seats: { label: "מושבי אמבטיה", why: "תמיכה בטוחה במים" },
  towels: { label: "מגבות", why: "מגבות עם כובע שומרות על חום אחרי הרחצה" },
  changing_pads: { label: "משטחי החתלה", why: "משטח רך ורחיץ על השידה" },
  toiletries: { label: "תמרוקים", why: "סבון, שמפו וקרם עדינים" },
  health: { label: "מדחום ובריאות", why: "מדחום ושואב אף, כדי שיהיו בבית כשצריך" },
  grooming: { label: "ציפורניים ושיער", why: "מספריים, מסרק ומברשת שיניים" },
  diapering: { label: "פחי טיטולים וחיתולים", why: "חיתולים ומה שמסביבם" },
  potty: { label: "גמילה", why: "סיר ומקטין לשלב הגמילה" },
  activity_gyms: { label: "משטחי פעילות", why: "זמן בטן ומשחק מהשבועות הראשונים" },
  bouncers: { label: "נדנדות וטרמפולינות", why: "מקום בטוח להניח ולנדנד" },
  rattles: { label: "רעשנים", why: "הצעצוע הראשון ביד" },
  developmental_toys: { label: "צעצועי התפתחות", why: "לגעת, לשמוע ולגלות" },
  wooden_toys: { label: "צעצועי עץ", why: "צעצועים טבעיים ועמידים" },
  books: { label: "ספרים", why: "ספרי קרטון ובד לקריאה ראשונה" },
  bath_toys: { label: "צעצועי אמבטיה", why: "משחק במים בזמן הרחצה" },
  stroller_toys: { label: "צעצועים לעגלה ולרכב", why: "משהו לשחק בו בדרך" },
  walkers: { label: "הליכונים", why: "עוזרים לצעדים הראשונים" },
  plush_dolls: { label: "בובות", why: "חבר רך לחיבוק" },
  pretend_play: { label: "משחקי דמיון" },
  games_puzzles: { label: "משחקים ופאזלים" },
  ride_ons: { label: "רכיבה" },
  outdoor_play: { label: "משחק בחוץ" },
  bodysuits: { label: "בגדי גוף", why: "הבגד שלובשים כל יום, בכמה מידות" },
  newborn_sets: { label: "מארזי לידה", why: "מארז מתנה לרך הנולד" },
  rompers: { label: "אוברולים ורגליות", why: "בגד אחד מהכתפיים עד הרגליים" },
  everyday_clothing: { label: "חולצות, מכנסיים ושמלות", why: "בגדים ליום־יום ולאירועים" },
  sleepwear: { label: "פיג'מות", why: "נוח וחם לשינה" },
  clothing_accessories: { label: "כובעים, גרביים ואקססוריז", why: "כובע, גרביים וכפפות" },
  shoes: { label: "נעליים", why: "לצעדים הראשונים ואחריהם" },
  older_clothing: { label: "ביגוד מגיל שנתיים" },
  gates: { label: "שערי בטיחות", why: "חוסמים מדרגות ומטבח" },
  safety_accessories: { label: "אביזרי בטיחות", why: "מגני פינות, מנעולים ופקקים" },
};

export function needLabel(key: string): string {
  return NEEDS[key]?.label ?? key;
}

/**
 * Said in two places - the error table and the taken sheet - so it is written
 * once. "בזמן שהתלבטת" rather than the PRD's original "בזמן שמילאת": the hold
 * is placed on tap, before the handoff form (D33), so a guest who loses the
 * race loses it while deciding, not while filling anything in.
 */
const RACE_LOST = "בזמן שהתלבטת, אורח אחר לקח את הפריט";

type PrivacySection = {
  heading: string;
  body?: string;
  list?: readonly { lead: string; text: string }[];
  mailto?: boolean;
};

const PRIVACY_SECTIONS: readonly PrivacySection[] = [
  {
    heading: "מי מפעיל את האתר",
    body: "האתר הוא פיילוט פרטי לחברים, שמפעיל דניאל מור. לכל שאלה או בקשה אפשר לכתוב:",
    mailto: true,
  },
  {
    heading: "מה נשמר ולמה",
    list: [
      {
        lead: "זוגות",
        text: "כתובת המייל, כדי לשלוח קישורי כניסה והזמנה לבן או לבת הזוג. השמות והסיפור שכתבתם, התאריך המשוער, תמונת השער, כתובת המשלוח ומספרי ביט ופייבוקס, כדי להציג את הרשימה לאורחים.",
      },
      {
        lead: "אורחים",
        text: "אין חשבון. נשמרים שם וברכה, אם בחרתם לכתוב; אילו מתנות שמרתם, קניתם או השתתפתם בהן; ועוגייה אנונימית במכשיר הזה, כדי שנזהה את הפריטים ששמרתם.",
      },
    ],
  },
  {
    heading: "מי רואה מה",
    body: "האורחים רואים את הרשימה. כתובת המשלוח ומספר הביט או הפייבוקס מוצגים לאורח רק כשהוא לוחץ כדי לראות אותם, בזמן שהוא נותן מתנה. הזוג רואה מי נתן מה, לפי השמות שהאורחים בחרו לכתוב. שום מידע לא נמכר ולא מועבר לפרסום.",
  },
  {
    heading: "כסף",
    body: "אנחנו אף פעם לא מטפלים בכסף. התשלום עובר ישירות מהאורח לזוג בביט או בפייבוקס, או שהאורח קונה באתר של החנות עצמה.",
  },
  {
    heading: "ספקי שירות",
    body: "האתר ומסד הנתונים מאוחסנים ב-Railway, בשרתים באירופה. מיילי הכניסה נשלחים דרך Brevo.",
  },
  {
    heading: "עוגיות",
    body: "רק העוגיות שהאתר צריך כדי לעבוד: עוגיית הכניסה של הזוג, ועוגייה לכל רשימה אצל האורח. אין עוגיות של סטטיסטיקה או פרסום.",
  },
  {
    heading: "כמה זמן ואיך מוחקים",
    body: "המידע נשמר כל עוד הרשימה קיימת. כתבו לנו ונמחק רשימה עם כל המידע שלה, או שם וברכה של אורח:",
    mailto: true,
  },
];

export const copy = {
  /** G1 hero. */
  hero: {
    titleFor: (names: string) => `רשימת הלידה של ${names}`,
    progress: (claimed: number, total: number) => `נתפסו ${claimed} מתוך ${total} פריטים`,
    cta: "לראות את הרשימה",
    howItWorksTitle: "איך זה עובד",
    howItWorks: [
      "בוחרים מתנה מהרשימה",
      "קונים באתר החנות, או שולחים כסף ישירות אלינו",
      "מסמנים שרכשתם — כדי שאף אחד לא יקנה את אותו דבר פעמיים",
    ],
    defaultCoverAlt: "דובי חום-דבש יושב על בד פשתן שמנת",
    photoAlt: (names: string) => `${names} בבית`,
  },

  /** G2 grid states. */
  grid: {
    empty: (names: string) => `${names} עוד מכינים את הרשימה`,
    singleItem: "בינתיים יש פריט אחד ברשימה",
    fullyClaimed: "כל הפריטים ברשימה נתפסו. אפשר עוד לתת שי",
    noneInFilter: "אין פריטים בסינון הזה",
    offline: "משהו נתקע. לנסות שוב?",
    retry: "לנסות שוב",
  },

  /** Item card and detail. */
  item: {
    taken: "כבר נתפס",
    /* The guest who holds it, after dismissing the report (D35). Other guests
       still see `taken`. */
    heldByYou: "שמור לך",
    /* More than one unit. The single-unit badge stays `heldByYou`. */
    heldUnits: (count: string) => `שמרת לך ${count} יחידות`,
    purchasedUnits: (count: string) => `נרכשו ${count} יחידות`,
    howMany: "כמה יחידות?",
    fewer: "פחות",
    more: "עוד",
    groupGiftBadge: "מתנה משותפת",
    quantityRemaining: (remaining: number, wanted: number) =>
      `נשארו ${remaining} מתוך ${wanted}`,
    quantityLabel: "כמות",
    /* Carries the whole "reality lives at the chain" message on its own now
       that there is no stock state to carry part of it (D26). */
    priceMayDiffer: "המחיר מתעדכן באתר החנות",
    fullName: "השם המלא בחנות",
    /* The couple removed it while a guest had the page open. */
    gone: "הפריט הזה כבר לא ברשימה",
    detailCta: "אני קונה את זה",
    contributeCta: "להשתתף במתנה",
    sendGiftCta: "לשלוח מתנה",
  },

  /** G4 reserve and hand off. */
  handoff: {
    title: "הפריט נשמר לך",
    body: (itemName: string, chain: string) =>
      `סימנו ש${itemName} שמור לך. עכשיו ממשיכים לאתר ${chain} לקנייה. כשתחזרו, נשאל אם רכשתם — כדי שאף אחד אחר לא יקנה אותו.`,
    nameLabel: "למי להגיד תודה?",
    namePlaceholder: "השם הפרטי שלך (לא חובה)",
    continueTo: (chain: string) => `להמשיך לאתר ${chain}`,
    /* Hands the unit back rather than just closing the sheet (D33). */
    cancel: "ביטול",
    raceLost: RACE_LOST,
    /* D49: the couple's street, on tap, not in the page. */
    needAddress: (names: string) => `צריכים את כתובת המשלוח של ${names}?`,
    addressDoesNotTransfer: "הכתובת לא עוברת אוטומטית לאתר החנות",
    copyAddress: "העתקה",
    copiedAddress: "הכתובת הועתקה",
    addressLoading: "רגע…",
    entranceLine: (value: string) => `כניסה ${value}`,
    floorLine: (value: string) => `קומה ${value}`,
    apartmentLine: (value: string) => `דירה ${value}`,
    postalLine: (value: string) => `מיקוד ${value}`,
  },

  /** G5 the D12 self-report moment. */
  report: {
    title: "האם רכשת את הפריט?",
    body: "הסימון עוזר לשאר האורחים לא לקנות את אותו דבר. אפשר לתקן אחר כך.",
    yes: "כן, רכשתי",
    /* Was "עוד לא", which read as "not yet" and kept the item locked. An
       explicit no now frees it (D35), so the button says what it does. */
    no: "לא רכשתי, לשחרר את הפריט",
    /* The "I am still in the middle" answer is to dismiss the question, so it
       has to be stated rather than left for the guest to guess. */
    stillDeciding: "עוד באמצע? אפשר לסגור — הפריט נשאר שמור לכם",
  },

  /** Shared meter, when no amount line sits next to the bar. */
  meter: {
    name: "כמה כבר נאסף",
  },

  /** G6 group gift. */
  group: {
    title: "השתתפות במתנה",
    remaining: (remaining: string, total: string) => `נותרו ${remaining} מתוך ${total}`,
    contributors: (n: number) => `${n} אורחים כבר השתתפו`,
    anyAmountHelps: "כל סכום עוזר — גם קטן",
    otherAmount: "סכום אחר",
    customAmountPlaceholder: "כמה?",
    completeRest: (amount: string) => `להשלים את הסכום · ${amount}`,
    complete: "המתנה הושלמה. תודה לכל מי שהשתתף",
    funded: "הושלם",
    collectedOf: (contributed: string, target: string) => `${contributed} מתוך ${target}`,
  },

  /** G7 the cash envelope only. */
  fund: {
    /* No target and no meter, so the subtitle carries "any amount" instead of
       a remaining sum (D28). The envelope's own title names Bit and PayBox. */
    envelopeSubtitle: "כל סכום, ישירות אלינו",
    /* What the envelope has collected. No target follows it, so the sentence
       ends at the amount rather than at a "מתוך" (D28). */
    collected: "נאספו עד כה",
    send: (hasBit: boolean, hasPaybox: boolean) => {
      if (hasBit && hasPaybox) return "לשלוח בביט או בפייבוקס";
      if (hasBit) return "לשלוח בביט";
      if (hasPaybox) return "לשלוח בפייבוקס";
      return "לשלוח שי";
    },
    tile: (hasBit: boolean, hasPaybox: boolean) => {
      if (hasBit && hasPaybox) return "חיבוק בביט / פייבוקס 💛";
      if (hasBit) return "חיבוק בביט 💛";
      if (hasPaybox) return "חיבוק בפייבוקס 💛";
      return "חיבוק 💛";
    },
  },

  /** G8 the D13 contact reveal. */
  contact: {
    title: (names: string) => `צריכים את הפרטים של ${names}?`,
    body: "הכסף נשלח ישירות אליהם.",
    bodyFor: (hasBit: boolean, hasPaybox: boolean) => {
      if (hasBit && hasPaybox) return "הכסף נשלח ישירות אליהם בביט או בפייבוקס.";
      if (hasBit) return "הכסף נשלח ישירות אליהם בביט.";
      if (hasPaybox) return "הכסף נשלח ישירות אליהם בפייבוקס.";
      return "הכסף נשלח ישירות אליהם.";
    },
    copy: "העתקה",
    copied: "המספר הועתק",
    loading: "רגע…",
    amountReminder: "הסכום שבחרתם:",
    handleLabel: (method: "bit" | "paybox", name: string) =>
      method === "bit" ? `מספר הביט של ${name}` : `מספר הפייבוקס של ${name}`,
    appsLabel: (hasBit: boolean, hasPaybox: boolean) => {
      if (hasBit && hasPaybox) return "ביט / פייבוקס";
      if (hasBit) return "ביט";
      if (hasPaybox) return "פייבוקס";
      return "";
    },
    sent: "שלחתי",
    notSent: "עוד לא שלחתי",
  },

  /** G9 private blessing and confirmation (D17). */
  blessing: {
    title: (names: string) => `ברכה ל${names}`,
    privateNote: "הברכה פרטית — רק הם רואים אותה",
    nameLabel: "למי להגיד תודה?",
    namePlaceholder: "השם הפרטי שלך (לא חובה)",
    messagePlaceholder: (names: string) => `כמה מילים מהלב ל${names}…`,
    submit: "לצרף ברכה",
    skip: "לדלג",
    sendFailed: "הברכה לא נשלחה. לנסות שוב?",
  },

  confirmed: {
    title: "תודה, רשמנו את המתנה שלך",
    body: (names: string) => `${names} יראו שרכשת, וידעו למי להגיד תודה.`,
    /* Money is not a purchase, and this screen must not tell a guest who just
       sent ₪100 in Bit that the couple can see they bought something. Covers
       the envelope and a group gift. */
    giftBody: (names: string) => `${names} יראו את המתנה שלך, וידעו למי להגיד תודה.`,
    back: "חזרה לרשימה",
  },

  /** The already-taken sheet. */
  taken: {
    title: "אורח אחר כבר לקח את זה",
    body: (names: string) =>
      `הפריט הזה כבר נתפס. אפשר לבחור מתנה אחרת מהרשימה, או לתת שי ל${names}.`,
    /* Losing a live race is a different experience from opening something that
       was already gone, and the guest deserves to be told which happened. */
    raceBody: (names: string) =>
      `${RACE_LOST}. אפשר לבחור מתנה אחרת מהרשימה, או לתת שי ל${names}.`,
    raceRemaining: (names: string, count: string) =>
      `${RACE_LOST}. נשארו ${count} יחידות. אפשר לבחור מתנה אחרת מהרשימה, או לתת שי ל${names}.`,
    fundInstead: "לתת שי במקום",
  },

  /** G10 lifecycle and error shells. An unpublished registry has no shell of
      its own: it answers exactly like a wrong slug (D30). */
  shell: {
    notFound: "הרשימה לא נמצאה. אולי הקישור לא הועתק במלואו",
    closed: "הרשימה נסגרה. תודה לכל מי שהשתתף",
    genericError: "משהו נתקע. לנסות שוב?",
    rateLimited: "רגע, ננסה שוב עוד מעט",
  },

  common: {
    close: "סגירה",
    back: "חזרה",
    footer: "רשימת לידה",
  },

  /** /privacy, linked from the sign-in screen and the guest footer. */
  privacy: {
    title: "מדיניות פרטיות",
    lead: "בקצרה ובפשטות: מה נשמר, למה, ומי רואה את זה.",
    email: "daniel.3.mor@gmail.com",
    sections: PRIVACY_SECTIONS,
    updated: "עודכן לאחרונה: דצמבר 2026",
  },

  /** Hebrew calendar. Week starts on Sunday. */
  datePicker: {
    dialogLabel: "בחירת תאריך",
    prevMonth: "החודש הקודם",
    nextMonth: "החודש הבא",
    clear: "ניקוי",
    weekdays: [
      { short: "א׳", long: "יום ראשון" },
      { short: "ב׳", long: "יום שני" },
      { short: "ג׳", long: "יום שלישי" },
      { short: "ד׳", long: "יום רביעי" },
      { short: "ה׳", long: "יום חמישי" },
      { short: "ו׳", long: "יום שישי" },
      { short: "ש׳", long: "שבת" },
    ],
  },

  /** The couple's side. Nothing here is ever shown to a guest. */
  editor: {
    /* Inspect, not buy. Guest G4 keeps להמשיך לאתר for the purchase handoff. */
    viewOnSite: (chain: string | null) =>
      chain && chain.trim() ? `לראות באתר ${chain}` : "לראות באתר",
    /* ed-C0, the door. Deliberately not called "התחברות": there is no account to
       log into, and the mail is the whole mechanism (D23). */
    enter: {
      title: "לערוך את הרשימה שלכם",
      body: "נשלח קישור למייל. אין סיסמה ואין הרשמה.",
      emailLabel: "מייל",
      emailPlaceholder: "you@example.com",
      submit: "לשלוח לי קישור",
      sending: "שולחים…",
      /* Says nothing about whether the address is known. */
      sent: (email: string) => `שלחנו קישור ל${email}. הוא תקף ל-20 דקות.`,
      sentHint: "לא הגיע?",
      resend: "לשלוח שוב",
      resent: "שלחנו עוד קישור.",
      invalidEmail: "כתובת המייל לא נראית תקינה",
      linkDead: "הקישור לא תקף יותר. אפשר לבקש חדש.",
      signOut: "יציאה",
    },

    /* ed-C1, two questions. */
    wizard: {
      title: "בואו נתחיל",
      step: (current: number, total: number) => `שלב ${current} מתוך ${total}`,
      namesLabel: "איך לקרוא לכם?",
      namesPlaceholder: "השמות שלכם",
      namesHint: "זה מה שהאורחים יראו בכותרת",
      dueDateLabel: "מתי התאריך המשוער?",
      dueDateHint: "אפשר לדלג ולהוסיף אחר כך",
      cityLabel: "עיר",
      addressTitle: "כתובת למשלוח",
      addressHint: "מוצגת לאורחים רק כשהם קונים בחנות, לא ברשימה עצמה. אפשר לדלג.",
      streetLabel: "רחוב ומספר",
      streetPlaceholder: "רחוב ומספר בית",
      entranceLabel: "כניסה",
      floorLabel: "קומה",
      apartmentLabel: "דירה",
      notesLabel: "הערות נוספות",
      notesPlaceholder: "קוד לבניין, או איך למצוא את הכניסה",
      notesHint: "למקרים שהשדות למעלה לא מכסים",
      postalLabel: "מיקוד",
      postalPlaceholder: "7 ספרות",
      next: "הלאה",
      create: "ליצור את הרשימה",
      creating: "מכינים…",
    },

    gender: {
      label: "ילד או ילדה?",
      boy: "ילד",
      girl: "ילדה",
      unset: "עוד לא יודעים",
      save: "לשמור",
      saving: "שומרים…",
      saved: "נשמר",
    },

    dueDate: {
      title: "התאריך המשוער",
      save: "לשמור",
      saving: "שומרים…",
      saved: "נשמר",
    },

    /* ed-C2, the home screen. */
    home: {
      title: "הרשימה שלכם",
      itemCount: (n: number) => (n === 1 ? "פריט אחד" : `${n} פריטים`),
      claimed: (claimed: number, total: number) => `${claimed} מתוך ${total} נתפסו`,
      addItem: "להוסיף פריט",
      addEnvelope: "להוסיף ביט / פייבוקס",
      fundTitle: "חיבוק בביט / פייבוקס 💛",
      fundNeedsNumber: "חסר מספר",
      filterAll: "הכול",
      filterLabel: "סינון לפי קטגוריה",
      preview: "לראות איך זה נראה לאורחים",
      share: "לשתף בוואטסאפ",
      remove: "להסיר",
      removed: "הוסר מהרשימה",
      undo: "לבטל",
      /* D30: the only place an unpublished list is ever named, and it is named to
         its owner, not to a guest. */
      unpublishedTitle: "הרשימה עוד לא פורסמה",
      unpublishedBody: "אף אחד לא יכול לראות אותה עד שתפרסמו. הקישור לא יעבוד עד אז.",
      publish: "לפרסם את הרשימה",
      publishing: "מפרסמים…",
      publishedTitle: "הרשימה פורסמה",
      closedTitle: "הרשימה סגורה",
      closedBody: "מי שפותח את הקישור רואה תודה ולא יכול לתת עוד.",
      reopen: "לפתוח מחדש",
      reopening: "פותחים…",
      linkLabel: "הקישור לשליחה",
      copyLink: "העתקה",
      copiedLink: "הקישור הועתק",
      emptyTitle: "אין עוד כלום ברשימה",
      /* Item rows. A claimed item is not editable down to zero (see the API), so
         the row says why rather than offering a control that will refuse. */
      itemTaken: "נתפס",
      itemHidden: "מוסתר מהאורחים",
      itemGroupGift: "מתנה משותפת",
      itemContributed: (amount: string) => `${amount} כבר נאספו`,
      settings: "הגדרות",
    },

    /* Header gear on home. Story, list colour, payment and address live here, not on the list. */
    settings: {
      title: "הגדרות",
      gearLabel: "הגדרות",
      signOut: "לצאת מהחשבון",
      groups: {
        guests: "מה שהאורחים רואים",
        giving: "כשאורח נותן מתנה",
        birth: "הלידה",
        together: "מי עורך",
        list: "הרשימה",
      },
      hints: {
        story: "תמונה ושתי שורות עליכם",
        gender: "הצבעים של הרשימה",
        address: "לאן שולחים מתנות מהחנות",
        dueDateEmpty: "עוד לא בחרתם",
        partners: "מי עוד עורך את הרשימה איתכם",
      },
      lifecycle: {
        closeTitle: "לסגור את הרשימה",
        closeHint: "אורחים יראו תודה ולא יוכלו לתת עוד",
        confirmTitle: "לסגור את הרשימה?",
        confirmBody:
          "מי שיפתח את הקישור יראה תודה, ולא יוכל לשמור פריט או לשלוח שי. מי שכבר שמר פריט עדיין יוכל לספר אם קנה. אפשר לפתוח מחדש מתי שתרצו.",
        confirm: "לסגור",
        closing: "סוגרים…",
        cancel: "ביטול",
        reopenTitle: "לפתוח את הרשימה מחדש",
        reopenHint: "אורחים יוכלו שוב לשמור פריטים ולשלוח שי",
        notPublished: "אפשר לסגור רק רשימה שפורסמה",
      },
    },

    partners: {
      title: "שותפים לרשימה",
      inviteLabel: "להוסיף שותף או שותפה לפי מייל",
      emailPlaceholder: "name@example.com",
      invite: "להזמין",
      inviting: "שולחים…",
      invited: "שלחנו קישור למייל",
      peopleTitle: "מי עורך את הרשימה",
      you: "(אתם)",
      roleOwner: "בעלים",
      roleEditor: "עריכה",
      roleInvited: "בהמתנה",
      options: (email: string) => `אפשרויות עבור ${email}`,
      resend: "לשלוח שוב",
      resent: "שלחנו את הקישור שוב",
      cancelInvite: "לבטל הזמנה",
      cancelled: "ההזמנה בוטלה",
      remove: "להסיר",
      removeTitle: "להסיר מהרשימה?",
      removeBody:
        "הם לא יוכלו יותר לערוך את הרשימה, והכניסה שלהם תיפסק מיד. הרשימה עצמה נשארת, עם כל מה שכבר ניתן.",
      removeConfirm: "כן, להסיר",
      removing: "מסירים…",
      leave: "לעזוב את הרשימה",
      leaveTitle: "לעזוב את הרשימה?",
      leaveBody:
        "לא תוכלו יותר לערוך אותה. בכניסה הבאה עם המייל הזה תיפתח לכם רשימה חדשה. מה שאורחים כבר נתנו נשאר כאן.",
      leaveConfirm: "כן, לעזוב",
      leaving: "עוזבים…",
      cancel: "ביטול",
      partnerExists: "כבר יש שותפים לרשימה. אפשר אדם אחד.",
      ownEmail: "זה המייל שלכם. צריך את המייל של האדם השני.",
      invitePending: "כבר יש הזמנה פתוחה. אפשר לשלוח שוב או לבטל.",
      notOwner: "רק מי שפתח את הרשימה יכול להסיר שותפים.",
      ownerCannotLeave: "מי שפתח את הרשימה לא יכול לעזוב אותה.",
      cannotRemoveOwner: "אי אפשר להסיר את מי שפתח את הרשימה.",
      noInvite: "אין הזמנה פתוחה.",
      mailRateLimited: "שלחנו כבר כמה מיילים לכתובת הזו. אפשר לנסות שוב בעוד שעה.",
    },

    invite: {
      title: "הזמנה לרשימה",
      choiceTitle: "יש לכם כבר רשימה",
      joinLead: (names: string) => `${names} מזמינים אותך לערוך את הרשימה שלהם`,
      joinHint: "אחרי ההצטרפות שניכם עורכים את אותה רשימה.",
      join: "להצטרף לרשימה",
      joinTheirs: (names: string) => `להצטרף לרשימה של ${names}`,
      keepMine: "להישאר עם הרשימה שלי",
      count: (count: number) =>
        count === 0 ? "עוד אין בה פריטים" : count === 1 ? "פריט אחד" : `${count} פריטים`,
      open: "פתוחה לאורחים",
      draft: "עוד לא פורסמה",
      joinNote:
        "אם תצטרפו, הרשימה שלכם לא תישאר פתוחה. בלי מתנות מאורחים היא נמחקת. אם כבר יש בה מתנות, היא יורדת מהאוויר ונשמרת.",
      keepNote: "ההזמנה תיסגר, והרשימה שלכם נשארת שלכם.",
      forAddress: "ההזמנה נשלחה אל",
      expiredTitle: "ההזמנה כבר לא בתוקף",
      expiredBody:
        "הקישור נוצל, בוטל, או שפג תוקפו. אפשר לבקש הזמנה חדשה, או להיכנס עם המייל שלכם.",
      enter: "לכניסה",
    },

    /* The street guests copy at checkout (D49). Same fields as wizard step 2. */
    address: {
      title: "כתובת למשלוח",
      body: "אורחים שקונים בחנות יוכלו להעתיק את זה בקופה. זה לא מופיע ברשימה עצמה.",
      save: "לשמור",
      saving: "שומרים…",
      saved: "נשמר",
    },

    /* The number D13 reveals. The list tile is the same thing as this screen. */
    payment: {
      title: "ביט ופייבוקס",
      explainer:
        "זה המספר לחיבוק ברשימה. אורחים מעתיקים אותו בביט ובפייבוקס. הכסף מגיע אליכם, אנחנו לא נוגעים בו.",
      numberRequired: "צריך מספר כדי שאורחים יוכלו לשלוח",
      handleLabel: "מספר טלפון",
      handlePlaceholder: "מספר נייד",
      displayNameLabel: "על שם מי המספר?",
      displayNamePlaceholder: "השם שיופיע לאורחים",
      displayNameHint: "אפשר לשנות. אם ריק, האורחים יראו את השם שלכם מהרשימה.",
      save: "לשמור",
      saving: "שומרים…",
      saved: "נשמר",
    },

    /* ed-C6. The story is public on the hero. The cover is an upload or a preset (D64). */
    story: {
      title: "הסיפור והתמונה",
      body: "זה מה שמופיע בראש העמוד שהאורחים פותחים, וגם בתצוגה המקדימה בוואטסאפ.",
      storyLabel: "כמה מילים עלינו",
      storyPlaceholder: "כמה מילים מכם לאורחים…",
      coverTitle: "תמונת הרשימה",
      upload: "להעלות תמונה",
      uploading: "מעלים…",
      reposition: "למקם מחדש",
      remove: "להסיר תמונה",
      presetsLabel: "תמונות מוכנות",
      positionTitle: "למקם את התמונה",
      positionHint: "גררו את התמונה. החיצים מזיזים, והמחוון מקרב.",
      zoom: "קירוב",
      cancel: "לבטל",
      tooLarge: "התמונה גדולה מדי. אפשר עד 10 מ״ב",
      badType: "אפשר JPEG, PNG, WebP או תמונה מהאייפון",
      save: "לשמור",
      saving: "שומרים…",
      saved: "נשמר",
    },

    /* ed-C7. Owner-only; unpublished /r/{slug} still 404s (D30). */
    preview: {
      banner: "זו התצוגה שהאורחים רואים",
      back: "חזרה לעריכה",
    },

    /* C8 leftover after D48: WhatsApp, the preview card, and a QR for the ברית. */
    share: {
      title: "לשתף את הרשימה",
      body: "שולחים את הקישור בוואטסאפ, או מדפיסים את הקוד לברית.",
      messageLabel: "ההודעה",
      defaultMessage: "היי, פתחנו רשימת לידה — הכול מרוכז בקישור אחד:",
      whatsapp: "לשתף בוואטסאפ",
      copyLink: "העתקה",
      copiedLink: "הקישור הועתק",
      previewLabel: "איך זה ייראה בוואטסאפ",
      previewFallback: "בלי תמונת כיסוי עדיין",
      qrLabel: "קוד לברית",
      qrHint:
        "מדפיסים ומשאירים ליד המתנות, כדי שאורחים יפתחו את הרשימה בלי להעתיק קישור.",
    },

    /* ed-C9. Names and amounts the guest page never carries (D15, D52). */
    tracker: {
      title: "מעקב מתנות",
      heldTitle: "שמורים, עוד בלי תשובה",
      heldHint:
        "אורח שמר את הפריט ועוד לא סיפר אם קנה. אם זה נתקע, אפשר להחזיר אותו לרשימה.",
      purchasedTitle: "נרכשו",
      moneyTitle: "שי ומתנות משותפות",
      moneyHint: "לפי מה שהאורחים סיפרו. הכסף עבר אליכם ישירות בביט או בפייבוקס.",
      fundItem: "שי בביט / פייבוקס",
      blessingsTitle: "ברכות",
      noName: "בלי שם",
      statusHeld: "נתפס",
      statusPurchased: "נרכש",
      markedByYou: "סימנתם בעצמכם",
      hiddenItem: "מוסתר מהאורחים",
      forItem: (title: string) => `על ${title}`,
      age: (days: number) =>
        days <= 0
          ? "היום"
          : days === 1
            ? "אתמול"
            : days === 2
              ? "לפני יומיים"
              : `לפני ${days} ימים`,
      release: "להחזיר לרשימה",
      markPurchased: "לסמן שנרכש",
      releaseHeldBody:
        "הפריט יחזור להיות פנוי, ואורחים אחרים יוכלו לקחת אותו. האורח לא יקבל על זה הודעה.",
      releasePurchasedBody:
        "הפריט יחזור להיות פנוי. אם מישהו כבר קנה אותו, אורח אחר עלול לקנות אותו שוב.",
      releaseConfirm: "כן, להחזיר לרשימה",
      cancel: "ביטול",
      working: "רגע…",
      empty: "עוד אין מתנות. כשאורחים ישמרו פריט או ישלחו שי, זה יופיע כאן.",
      unpublished: "הרשימה עוד לא פורסמה, אז עוד אין כאן מתנות.",
      stateChanged: "המצב של המתנה השתנה בינתיים. המסך עודכן.",
      notFound: "המתנה הזאת כבר לא ברשימה.",
    },

    /* ed-C3, adding. */
    add: {
      title: "להוסיף פריט",
      searchTab: "מהחנויות",
      manualTab: "משהו אחר",
      searchPlaceholder: "מה מחפשים? עגלה, מיטה, בקבוקים…",
      search: "חיפוש",
      clear: "ניקוי",
      all: "הכול",
      results: "תוצאות",
      filters: "סינון",
      stores: "חנויות",
      brand: "מותג",
      brandSearch: "חיפוש מותג",
      brandEmpty: "אין מותג שמתאים",
      price: "מחיר",
      priceUpTo: "עד",
      priceOver: "מעל",
      saleOnly: "רק מבצעים",
      sort: "מיון",
      sortRelevance: "מומלץ",
      sortPriceAsc: "מחיר מהנמוך",
      sortPriceDesc: "מחיר מהגבוה",
      clearAll: "לנקות הכול",
      showResultsLead: "להציג",
      showMore: "להציג עוד",
      clearFilters: "לנקות את הסינון",
      noFilteredResults: "אין פריטים שמתאימים לסינון.",
      noResults: "לא מצאנו כלום. אפשר להוסיף את זה ידנית.",
      browsePrompt: "אפשר לחפש, או לבחור קטגוריה",
      needsHeading: "לא בטוחים מה צריך? מתחילים מכאן",
      needsStores: "חנויות",
      needsProgress: (done: number, total: number) =>
        `${done} מתוך ${total} בסיסיים ברשימה`,
      needsDue: "תאריך משוער:",
      needsOnList: "יש ברשימה",
      needsEmpty: "אין עדיין בקטלוג. אפשר לחפש",
      needsBack: "כל הצרכים",
      showAll: (n: number) => `לכל ה־${n.toLocaleString("en-US")}`,
      shownOf: (shown: number, total: number) =>
        `מוצגים ${shown.toLocaleString("en-US")} מתוך ${total.toLocaleString("en-US")}`,
      jumpTo: (label: string, n: number) =>
        `מחפשים ${label}? לכל ה־${n.toLocaleString("en-US")}`,
      needsMoreKinds: (n: number) => (n === 1 ? "עוד סוג אחד" : `עוד ${n} סוגים`),
      suggestions: (n: number) => (n === 1 ? "הצעה אחת" : `${n} הצעות`),
      colours: (n: number) => `${n} צבעים`,
      pickColour: "בחרו צבע",
      pickColourFirst: "בוחרים צבע ואז מוסיפים",
      addThis: "להוסיף",
      added: "נוסף לרשימה",
      onList: "כבר ברשימה",
      manualTitleLabel: "מה זה?",
      manualTitlePlaceholder: "מה תרצו להוסיף?",
      manualPriceLabel: "מחיר משוער",
      manualPricePlaceholder: "בשקלים, לא חובה",
      manualCategoryLabel: "קטגוריה",
      manualSubmit: "להוסיף לרשימה",
      pasteLabel: "קישור מהחנות",
      pastePlaceholder: "הדביקו קישור למוצר",
      pasteHint: "מעתיקים משילב, מוצצים, עגליס או בייבי סטאר ומדביקים כאן",
      pastePending: "בודקים את הקישור",
      pasteNotUrl: "זה לא קישור. העתיקו את הכתובת עצמה.",
      pasteNotProduct: "זה לא עמוד של מוצר. פתחו מוצר אחד והעתיקו שוב.",
      pasteSupportedStores: "כרגע אפשר להוסיף קישורים משילב, מוצצים, עגליס ובייבי סטאר.",
      pasteSupportedManual: (tab: string) =>
        `אפשר להוסיף פריט בלי קישור בלשונית "${tab}"`,
      pasteUnknownHost: "את החנות הזאת לא קראנו. אפשר למלא ידנית.",
      pasteFetchFailed: "החנות לא ענתה.",
      pasteFetchFailedDetail: "לא הצלחנו לבדוק. אפשר למלא את הפריט ידנית.",
      pasteRetry: "לנסות שוב",
      pasteBadDocument: "לא הצלחנו לקרוא את המוצר. אפשר למלא ידנית.",
      pasteVariantHeading: "בחרו מידה או צבע",
      pasteAlreadyOnList: "הפריט כבר ברשימה",
      quantityLabel: "כמה מהם?",
      noteLabel: "הערה לאורחים",
      notePlaceholder: "למשל: בצבע אפור, או ׳יש לנו כבר אחד׳",
    },

    /* ed-C4, item settings. */
    itemSettings: {
      title: "הגדרות פריט",
      quantityLabel: "כמה מהם אתם רוצים?",
      quantityClaimed: (n: number) => `${n} כבר נתפסו — אי אפשר לרדת מתחת לזה`,
      noteLabel: "הערה לאורחים",
      priceLabel: "מחיר",
      groupGiftLabel: "לאפשר מתנה משותפת",
      groupGiftHint: "כמה אורחים משתתפים בסכום. מתאים לפריטים יקרים.",
      groupGiftHintExpensive: "פריט יקר — שווה לאפשר מתנה משותפת",
      groupGiftLocked: "אורחים כבר השתתפו בסכום, אז אי אפשר לכבות את זה",
      quantityLocked: "אורחים כבר תפסו את הפריטים האלה, אז אי אפשר לרדת מתחת לזה",
      groupGiftNeedsPrice: "צריך מחיר כדי לאפשר מתנה משותפת",
      groupGiftNeedsSingle: "מתנה משותפת עובדת על פריט אחד",
      save: "לשמור",
      saving: "שומרים…",
      saved: "נשמר",
      remove: "להסיר מהרשימה",
      removeTaken: "הפריט נתפס, אז הוא ייעלם מהאורחים אבל יישאר אצלכם",
      removeContributed: "אורחים כבר השתתפו בסכום, אז הוא ייעלם מהאורחים אבל יישאר אצלכם",
      removeConfirm: "להסיר את הפריט מהרשימה?",
      removeConfirmTaken: "להסתיר מהאורחים",
      removeCancel: "לא להסיר",
    },
  },
} as const;

/** Above this, the item settings screen suggests group gifting (PRD ed-C4). */
export const GROUP_GIFT_HINT_AGOROT = 40_000;

/**
 * API error code to Hebrew. Unknown codes fall through to the generic row.
 *
 * Deliberately not exhaustive. `reservation_not_found`, `reservation_released`
 * and `idempotency_key_reused` are real codes with no row here: each means the
 * client and the server disagree about state, and the honest thing to show for
 * that is "משהו נתקע. לנסות שוב?" rather than an explanation of our bug.
 */
export const ERROR_COPY: Record<string, string> = {
  registry_not_found: copy.shell.notFound,
  registry_closed: copy.shell.closed,
  item_already_reserved: copy.handoff.raceLost,
  item_not_found: copy.item.gone,
  fund_complete: copy.group.complete,
  rate_limited: copy.shell.rateLimited,
  payment_handle_unset: "עוד אין לנו מספר להעביר. אפשר לתת שי אחר כך, או לשאול את הזוג",

  // The couple's side. A refusal here is almost always the API protecting
  // something a guest already did, so it is worth saying which thing.
  invalid_email: copy.editor.enter.invalidEmail,
  partner_exists: copy.editor.partners.partnerExists,
  own_email: copy.editor.partners.ownEmail,
  invite_pending: copy.editor.partners.invitePending,
  not_owner: copy.editor.partners.notOwner,
  owner_cannot_leave: copy.editor.partners.ownerCannotLeave,
  cannot_remove_owner: copy.editor.partners.cannotRemoveOwner,
  no_invite: copy.editor.partners.noInvite,
  mail_rate_limited: copy.editor.partners.mailRateLimited,
  link_invalid: copy.editor.enter.linkDead,
  link_used: copy.editor.enter.linkDead,
  link_expired: copy.editor.enter.linkDead,
  quantity_below_claimed: copy.editor.itemSettings.quantityLocked,
  group_gift_has_money: copy.editor.itemSettings.groupGiftLocked,
  group_gift_needs_price: copy.editor.itemSettings.groupGiftNeedsPrice,
  group_gift_needs_single_unit: copy.editor.itemSettings.groupGiftNeedsSingle,
  registry_empty: copy.editor.home.emptyTitle,
  registry_not_published: copy.editor.settings.lifecycle.notPublished,
  gift_state_changed: copy.editor.tracker.stateChanged,
  gift_not_found: copy.editor.tracker.notFound,
  already_on_list: copy.editor.add.pasteAlreadyOnList,
  variant_required: copy.editor.add.pasteVariantHeading,
  cover_too_large: copy.editor.story.tooLarge,
  cover_bad_type: copy.editor.story.badType,
};

export function errorCopy(code: string | undefined): string {
  if (!code) return copy.shell.genericError;
  return ERROR_COPY[code] ?? copy.shell.genericError;
}

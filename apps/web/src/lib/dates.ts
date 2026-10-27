/** Calendar dates as `YYYY-MM-DD`, never as instants, so a day cannot drift across midnight. */

export function parseIsoDate(value: string): Date | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (!match) return null;
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const date = new Date(year, month - 1, day);
  if (
    date.getFullYear() !== year ||
    date.getMonth() !== month - 1 ||
    date.getDate() !== day
  ) {
    return null;
  }
  return date;
}

export function toIsoDate(date: Date): string {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

/** `d.M.yyyy`, the closed-field face of a date. */
export function formatIsoDate(value: string): string {
  const date = parseIsoDate(value);
  if (!date) return "";
  return `${date.getDate()}.${date.getMonth() + 1}.${date.getFullYear()}`;
}

export function monthKey(date: Date): string {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`;
}

export function startOfMonth(date: Date): Date {
  return new Date(date.getFullYear(), date.getMonth(), 1);
}

export function addDays(date: Date, days: number): Date {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate() + days);
}

export function isIsoInRange(iso: string, min?: string, max?: string): boolean {
  if (!parseIsoDate(iso)) return false;
  if (min && iso < min) return false;
  if (max && iso > max) return false;
  return true;
}

/** Six rows, Sunday in the first column. */
export function buildMonthGrid(month: Date): Date[] {
  const first = startOfMonth(month);
  const start = addDays(first, -first.getDay());
  return Array.from({ length: 42 }, (_, index) => addDays(start, index));
}

export function monthIsReachable(month: Date, min?: string, max?: string): boolean {
  const first = toIsoDate(startOfMonth(month));
  const last = toIsoDate(new Date(month.getFullYear(), month.getMonth() + 1, 0));
  if (max && first > max) return false;
  if (min && last < min) return false;
  return true;
}

function nearestEnabled(
  from: Date,
  step: 1 | -1,
  min?: string,
  max?: string,
): string | null {
  let cursor = from;
  for (let i = 0; i < 732; i++) {
    const iso = toIsoDate(cursor);
    if (isIsoInRange(iso, min, max)) return iso;
    cursor = addDays(cursor, step);
  }
  return null;
}

export function initialCursor(value: string, min?: string, max?: string): string {
  if (value && isIsoInRange(value, min, max)) return value;
  const today = new Date();
  const todayIso = toIsoDate(today);
  if (isIsoInRange(todayIso, min, max)) return todayIso;
  return (
    nearestEnabled(today, 1, min, max) ?? nearestEnabled(today, -1, min, max) ?? todayIso
  );
}

export function shiftCursor(
  current: string,
  deltaDays: number,
  min?: string,
  max?: string,
): string | null {
  const date = parseIsoDate(current);
  if (!date || deltaDays === 0) return null;
  const step: 1 | -1 = deltaDays > 0 ? 1 : -1;
  return nearestEnabled(addDays(date, deltaDays), step, min, max);
}

export function shiftCursorMonth(
  current: string,
  deltaMonths: number,
  min?: string,
  max?: string,
): string | null {
  const date = parseIsoDate(current);
  if (!date || deltaMonths === 0) return null;
  const targetMonth = new Date(date.getFullYear(), date.getMonth() + deltaMonths, 1);
  const last = new Date(
    targetMonth.getFullYear(),
    targetMonth.getMonth() + 1,
    0,
  ).getDate();
  const day = Math.min(date.getDate(), last);
  for (const candidate of [day, ...rangeAfter(day, last), ...rangeBefore(day)]) {
    const iso = toIsoDate(
      new Date(targetMonth.getFullYear(), targetMonth.getMonth(), candidate),
    );
    if (isIsoInRange(iso, min, max)) return iso;
  }
  return null;
}

function rangeAfter(day: number, last: number): number[] {
  const days: number[] = [];
  for (let cursor = day + 1; cursor <= last; cursor++) days.push(cursor);
  return days;
}

function rangeBefore(day: number): number[] {
  const days: number[] = [];
  for (let cursor = day - 1; cursor >= 1; cursor--) days.push(cursor);
  return days;
}

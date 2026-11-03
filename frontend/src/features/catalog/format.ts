import type { SlotFormat } from "./types";

const TIME_ZONE = "Europe/Moscow";

export const formatLabels: Record<SlotFormat, string> = {
  online: "Онлайн",
  offline: "Очно",
};

export function formatList(formats: SlotFormat[]): string {
  return formats.map((format) => formatLabels[format]).join(" · ");
}

export function formatPrice(priceRub: number): string {
  return `${new Intl.NumberFormat("ru-RU").format(priceRub)} ₽`;
}

const dateFormat = new Intl.DateTimeFormat("ru-RU", { timeZone: TIME_ZONE, day: "2-digit", month: "2-digit", year: "numeric" });
const clockFormat = new Intl.DateTimeFormat("ru-RU", { timeZone: TIME_ZONE, hour: "2-digit", minute: "2-digit" });
const weekdayFormat = new Intl.DateTimeFormat("ru-RU", { timeZone: TIME_ZONE, weekday: "long" });

/** 04.11.2026 */
export function formatDate(iso: string): string {
  return dateFormat.format(new Date(iso));
}

/** 04.11.2026, 10:00 */
export function formatSlotTime(iso: string): string {
  return `${formatDate(iso)}, ${formatClock(iso)}`;
}

/** 04.11.2026, 10:00–10:50 (конец на другой день — с датой) */
export function formatSlotRange(startIso: string, endIso: string): string {
  const end = formatDate(endIso) === formatDate(startIso) ? formatClock(endIso) : formatSlotTime(endIso);
  return `${formatSlotTime(startIso)}–${end}`;
}

/** «04.11.2026» → «2026-11-04»; ISO-дата проходит как есть; несуществующая дата → null. */
export function parseRuDate(value: string): string | null {
  const ru = /^(\d{2})\.(\d{2})\.(\d{4})$/.exec(value.trim());
  const iso = ru ? `${ru[3]}-${ru[2]}-${ru[1]}` : value.trim();
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso);
  if (!match) return null;
  const check = new Date(Date.UTC(+match[1], +match[2] - 1, +match[3]));
  return check.getUTCDate() === +match[3] && check.getUTCMonth() === +match[2] - 1 ? iso : null;
}

/** «2026-11-04» → «04.11.2026» */
export function isoToRuDate(iso: string): string {
  const [year, month, day] = iso.split("-");
  return `${day}.${month}.${year}`;
}

/** Маска ввода: оставляет цифры и расставляет точки — «04112026» → «04.11.2026». */
export function maskRuDate(value: string): string {
  const digits = value.replace(/\D/g, "").slice(0, 8);
  return [digits.slice(0, 2), digits.slice(2, 4), digits.slice(4)].filter(Boolean).join(".");
}

/** Границы календарного дня в Казани (UTC+3, без перехода на летнее время). */
export function dayRange(input: string): { from: string; to: string } | null {
  const date = parseRuDate(input);
  if (!date) return null;
  const start = new Date(`${date}T00:00:00+03:00`);
  if (Number.isNaN(start.getTime())) return null;
  const end = new Date(start.getTime() + 24 * 60 * 60 * 1000);
  return { from: start.toISOString(), to: end.toISOString() };
}

export function initials(name: string): string {
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((part) => part[0]!.toUpperCase()).join("");
}

/** Среда, 04.11.2026 */
export function formatDayLabel(iso: string): string {
  const weekday = weekdayFormat.format(new Date(iso));
  return `${weekday[0]!.toUpperCase()}${weekday.slice(1)}, ${formatDate(iso)}`;
}

export function formatClock(iso: string): string {
  return clockFormat.format(new Date(iso));
}

/** Группирует слоты по календарному дню в Казани, сохраняя порядок. */
export function groupByDay<T extends { starts_at: string }>(items: T[]): { day: string; items: T[] }[] {
  const groups = new Map<string, T[]>();
  for (const item of items) {
    const day = formatDayLabel(item.starts_at);
    groups.set(day, [...(groups.get(day) ?? []), item]);
  }
  return [...groups].map(([day, grouped]) => ({ day, items: grouped }));
}

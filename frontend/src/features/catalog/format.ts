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

export function formatSlotTime(iso: string): string {
  return new Intl.DateTimeFormat("ru-RU", {
    timeZone: TIME_ZONE,
    weekday: "short",
    day: "numeric",
    month: "long",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(iso));
}

/** Границы календарного дня в Казани (UTC+3, без перехода на летнее время). */
export function dayRange(date: string): { from: string; to: string } | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) return null;
  const start = new Date(`${date}T00:00:00+03:00`);
  if (Number.isNaN(start.getTime())) return null;
  const end = new Date(start.getTime() + 24 * 60 * 60 * 1000);
  return { from: start.toISOString(), to: end.toISOString() };
}

export function initials(name: string): string {
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((part) => part[0]!.toUpperCase()).join("");
}

export function formatDayLabel(iso: string): string {
  return new Intl.DateTimeFormat("ru-RU", { timeZone: TIME_ZONE, weekday: "long", day: "numeric", month: "long" }).format(new Date(iso));
}

export function formatClock(iso: string): string {
  return new Intl.DateTimeFormat("ru-RU", { timeZone: TIME_ZONE, hour: "2-digit", minute: "2-digit" }).format(new Date(iso));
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

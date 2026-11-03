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

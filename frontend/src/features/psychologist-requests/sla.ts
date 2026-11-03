/** Сколько осталось до срока: «2 ч 15 мин», «12 мин» или null, если срок прошёл. */
export function timeLeft(deadline: string, now: Date): string | null {
  const minutes = Math.floor((new Date(deadline).getTime() - now.getTime()) / 60_000);
  if (minutes < 0) return null;
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return hours ? `${hours} ч ${rest} мин` : `${rest} мин`;
}

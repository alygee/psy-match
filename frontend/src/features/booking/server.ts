import type { BookingRequestStatus } from "./types";

const apiBaseUrl = process.env.API_BASE_URL ?? "http://127.0.0.1:8000";

export async function fetchRequestStatus(token: string): Promise<BookingRequestStatus | null> {
  const response = await fetch(
    `${apiBaseUrl}/api/v1/booking-requests/manage/${encodeURIComponent(token)}`,
    { cache: "no-store" },
  );
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(`Booking status request failed: ${response.status}`);
  return (await response.json()) as BookingRequestStatus;
}

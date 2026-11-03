import type { PublicPsychologist, PublicPsychologistProfile } from "./types";

const apiBaseUrl = process.env.API_BASE_URL ?? "http://127.0.0.1:8000";

async function publicGet<T>(path: string): Promise<T | null> {
  const response = await fetch(`${apiBaseUrl}/api/v1/public${path}`, { cache: "no-store" });
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(`Public API request failed: ${response.status}`);
  return (await response.json()) as T;
}

export type CatalogFilters = { format?: string; from?: string; to?: string };

export async function fetchPsychologists(filters: CatalogFilters = {}): Promise<PublicPsychologist[]> {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value) params.set(key, value);
  }
  const query = params.size ? `?${params}` : "";
  return (await publicGet<PublicPsychologist[]>(`/psychologists${query}`)) ?? [];
}

export function fetchPsychologist(slug: string): Promise<PublicPsychologistProfile | null> {
  return publicGet<PublicPsychologistProfile>(`/psychologists/${encodeURIComponent(slug)}`);
}

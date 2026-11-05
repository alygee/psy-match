import type { MetadataRoute } from "next";

import { fetchPsychologists } from "@/features/catalog/api";
import { siteUrl } from "@/lib/site";

export const dynamic = "force-dynamic";

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const psychologists = await fetchPsychologists();
  return [
    { url: `${siteUrl}/`, changeFrequency: "daily", priority: 1 },
    { url: `${siteUrl}/privacy`, changeFrequency: "yearly", priority: 0.1 },
    ...psychologists.map((psychologist) => ({
      url: `${siteUrl}/psychologists/${psychologist.slug}`,
      changeFrequency: "daily" as const,
      priority: 0.8,
    })),
  ];
}

import type { Metadata } from "next";

import { formatList, formatPrice } from "@/features/catalog/format";
import type { PublicPsychologist } from "@/features/catalog/types";

function truncate(text: string, max: number): string {
  const clean = text.replace(/\s+/g, " ").trim();
  return clean.length <= max ? clean : `${clean.slice(0, max - 1).trimEnd()}…`;
}

/** Метаданные строятся только из публичных полей: без адреса и контактов. */
export function buildProfileMetadata(profile: PublicPsychologist, siteUrl: string): Metadata {
  const title = `${profile.display_name} — психолог в Казани`;
  const prefix = `${formatList(profile.formats)}, ${formatPrice(profile.price_rub)}. ${profile.neighborhood}. `;
  const description = truncate(prefix + profile.bio, 160);
  const url = `${siteUrl}/psychologists/${profile.slug}`;
  return {
    title,
    description,
    alternates: { canonical: url },
    openGraph: {
      title, description, url, type: "profile", locale: "ru_RU",
      ...(profile.photo_url ? { images: [{ url: `${siteUrl}${profile.photo_url}`, alt: profile.display_name }] } : {}),
    },
  };
}

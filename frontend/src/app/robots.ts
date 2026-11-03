import type { MetadataRoute } from "next";

import { siteUrl } from "@/lib/site";

export const privatePaths = ["/admin", "/psychologist/", "/login", "/change-password", "/requests", "/api/"];

// Читает SITE_NOINDEX во время запроса, а не при сборке образа.
export const dynamic = "force-dynamic";

export default function robots(): MetadataRoute.Robots {
  if (process.env.SITE_NOINDEX === "true") {
    return { rules: { userAgent: "*", disallow: "/" } };
  }
  return {
    rules: { userAgent: "*", allow: "/", disallow: privatePaths },
    sitemap: `${siteUrl}/sitemap.xml`,
  };
}

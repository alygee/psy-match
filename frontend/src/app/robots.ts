import type { MetadataRoute } from "next";

import { siteUrl } from "@/lib/site";

export const privatePaths = ["/admin", "/psychologist/", "/login", "/change-password", "/requests", "/api/"];

export default function robots(): MetadataRoute.Robots {
  return {
    rules: { userAgent: "*", allow: "/", disallow: privatePaths },
    sitemap: `${siteUrl}/sitemap.xml`,
  };
}

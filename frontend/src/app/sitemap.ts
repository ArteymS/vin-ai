import type { MetadataRoute } from "next";
import { CITIES, PART_SLUGS, POPULAR_MODELS, POPULAR_OEM_ARTICLES } from "@/lib/geoData";

export default function sitemap(): MetadataRoute.Sitemap {
  const baseUrl = process.env.NEXT_PUBLIC_SITE_URL || "http://localhost:3000";
  const now = new Date();

  const staticRoutes: MetadataRoute.Sitemap = [
    "",
    "/vin",
    "/garage",
    "/orders",
    "/b2b",
    "/channels",
    "/analytics",
    "/legal/oferta",
    "/legal/returns",
    "/legal/privacy",
  ].map((path) => ({
    url: `${baseUrl}${path}`,
    lastModified: now,
    changeFrequency: "daily",
    priority: path === "" || path === "/vin" ? 1.0 : 0.8,
  }));

  const oemRoutes: MetadataRoute.Sitemap = POPULAR_OEM_ARTICLES.map((item) => ({
    url: `${baseUrl}/oem/${encodeURIComponent(item.article)}`,
    lastModified: now,
    changeFrequency: "weekly",
    priority: 0.85,
  }));

  const geoRoutes: MetadataRoute.Sitemap = [];
  for (const city of CITIES) {
    geoRoutes.push(
      { url: `${baseUrl}/${city.slug}`, lastModified: now, changeFrequency: "daily", priority: 0.9 },
      { url: `${baseUrl}/${city.slug}/gruzovye`, lastModified: now, changeFrequency: "daily", priority: 0.85 },
      { url: `${baseUrl}/${city.slug}/b2b-sto`, lastModified: now, changeFrequency: "weekly", priority: 0.85 },
      { url: `${baseUrl}/${city.slug}/kontraktnye`, lastModified: now, changeFrequency: "weekly", priority: 0.8 },
      { url: `${baseUrl}/${city.slug}/moto`, lastModified: now, changeFrequency: "weekly", priority: 0.8 }
    );
    // Anti-thin-content SEO protection: top-15 Tier-1 cities get full model × 30 parts tree (~23k URLs),
    // while #16..#100 cities get city hubs + top-15 models (all 100×53×30 URLs remain dynamically reachable).
    const modelsForCity = city.rank <= 15 ? POPULAR_MODELS : POPULAR_MODELS.slice(0, 15);
    for (const m of modelsForCity) {
      geoRoutes.push({
        url: `${baseUrl}/${city.slug}/${m.brand}/${m.model}`,
        lastModified: now,
        changeFrequency: "weekly",
        priority: 0.75,
      });
      if (city.rank <= 15) {
        for (const p of PART_SLUGS) {
          geoRoutes.push({
            url: `${baseUrl}/${city.slug}/${m.brand}/${m.model}/${p.slug}`,
            lastModified: now,
            changeFrequency: "weekly",
            priority: 0.7,
          });
        }
      }
    }
  }

  return [...staticRoutes, ...oemRoutes, ...geoRoutes];
}

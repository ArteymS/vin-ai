import React from "react";
import type { Metadata } from "next";
import { AiProcurementWorkbench } from "@/components/AiProcurementWorkbench";
import { POPULAR_OEM_ARTICLES } from "@/lib/geoData";

interface OemArticlePageProps {
  params: Promise<{ article: string }>;
}

export async function generateMetadata({ params }: OemArticlePageProps): Promise<Metadata> {
  const { article } = await params;
  const decoded = decodeURIComponent(article).toUpperCase();
  const known = POPULAR_OEM_ARTICLES.find((a) => a.article.toUpperCase() === decoded);
  return {
    title: `${decoded} — купить оригинал, аналоги и контракт ${known ? `(${known.name})` : ""} | VIN.AI`,
    description: `Артикул ${decoded}: наличие на складах Rossko, Berg, Армтек и ЕвроАвто, 4 корзины (Контракт, Бюджет, Оптимум, Оригинал) и оплата через ЮKassa.`,
  };
}

export default async function OemArticlePage({ params }: OemArticlePageProps) {
  const { article } = await params;
  const decoded = decodeURIComponent(article).toUpperCase();
  const known = POPULAR_OEM_ARTICLES.find((a) => a.article.toUpperCase() === decoded);

  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "Product",
    sku: decoded,
    mpn: decoded,
    name: known ? `${known.brand} ${known.name} (${decoded})` : `Автозапчасть артикул ${decoded}`,
    brand: { "@type": "Brand", name: known?.brand || "OEM / OES" },
    description: `Подбор оригинала, Tier-1 аналогов, СТМ VIN.AI ProLine и проверенного контракта для артикула ${decoded}.`,
  };

  return (
    <>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }}
      />
      <AiProcurementWorkbench
        initialCity="moskva"
        initialCityName={`Артикул ${decoded} · Кроссы и наличие`}
        initialVehicleType={known?.segment || "passenger"}
        initialVin={known?.vin || ""}
        initialQuery={known ? `${known.name} артикул ${decoded}` : `Подобрать оригинал и аналоги по артикулу ${decoded}`}
      />
    </>
  );
}

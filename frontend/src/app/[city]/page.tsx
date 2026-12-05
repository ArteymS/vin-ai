import React from "react";
import type { Metadata } from "next";
import { AiProcurementWorkbench } from "@/components/AiProcurementWorkbench";
import { resolveCity } from "@/lib/geoData";

interface CityPageProps {
  params: Promise<{ city: string }>;
}

export async function generateMetadata({ params }: CityPageProps): Promise<Metadata> {
  const { city } = await params;
  const meta = resolveCity(city);
  return {
    title: `VIN.AI ${meta.name} — Подбор и доставка автозапчастей по VIN и фото СТС`,
    description: `ИИ-подбор запчастей ${meta.inCity}: легковые, грузовые и мото. ${meta.hubNote}. Оплата через ЮKassa (СБП, карта, B2B-счёт).`,
  };
}

export default async function CityHomePage({ params }: CityPageProps) {
  const { city } = await params;
  const meta = resolveCity(city);

  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "AutoPartsStore",
    name: `VIN.AI ${meta.name}`,
    areaServed: meta.name,
    description: meta.hubNote,
  };

  return (
    <>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }}
      />
      <AiProcurementWorkbench initialCity={meta.slug} initialCityName={meta.name} />
    </>
  );
}

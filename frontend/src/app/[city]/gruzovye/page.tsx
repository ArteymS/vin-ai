import React from "react";
import type { Metadata } from "next";
import { AiProcurementWorkbench } from "@/components/AiProcurementWorkbench";
import { resolveCity } from "@/lib/geoData";

interface CityTrucksPageProps {
  params: Promise<{ city: string }>;
}

export async function generateMetadata({ params }: CityTrucksPageProps): Promise<Metadata> {
  const { city } = await params;
  const meta = resolveCity(city);
  return {
    title: `Грузовые запчасти ${meta.inCity} — SITRAK, КАМАЗ К5, Shacman, SAF | VIN.AI`,
    description: `Подбор запчастей для тягачей, полуприцепов SAF/BPW и LCV ${meta.inCity} с доставкой ТК и оплатой по B2B-счёту ЮKassa.`,
  };
}

export default async function CityTrucksPage({ params }: CityTrucksPageProps) {
  const { city } = await params;
  const meta = resolveCity(city);

  return (
    <AiProcurementWorkbench
      initialCity={meta.slug}
      initialCityName={`${meta.name} · Грузовые и коммерция`}
      initialVehicleType="truck"
      initialProfileType="b2b"
      initialVin="LZZ5CLVB8PN109842"
      initialQuery="Подбор для тягача SITRAK C7H и осей полуприцепа SAF"
    />
  );
}

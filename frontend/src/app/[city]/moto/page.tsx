import React from "react";
import type { Metadata } from "next";
import { AiProcurementWorkbench } from "@/components/AiProcurementWorkbench";
import { resolveCity } from "@/lib/geoData";

interface CityMotoPageProps {
  params: Promise<{ city: string }>;
}

export async function generateMetadata({ params }: CityMotoPageProps): Promise<Metadata> {
  const { city } = await params;
  const meta = resolveCity(city);
  return {
    title: `Мотозапчасти ${meta.inCity} — Honda, Yamaha, BMW Motorrad, цепи 525 и расходники | VIN.AI`,
    description: `Подбор мотозапчастей и экипировки ${meta.inCity} по VIN/раме: колодки Nissin/Brembo, фильтры Hiflofiltro, цепи DID VX3. Оплата СБП и По частям ЮKassa.`,
  };
}

export default async function CityMotoPage({ params }: CityMotoPageProps) {
  const { city } = await params;
  const meta = resolveCity(city);

  return (
    <AiProcurementWorkbench
      initialCity={meta.slug}
      initialCityName={`${meta.name} · Мотозапчасти`}
      initialVehicleType="moto"
      initialProfileType="b2c"
      initialVin="JH2PC4008MK401122"
      initialQuery="Передние колодки Nissin и приводная цепь 525 на Honda CBR600RR"
    />
  );
}

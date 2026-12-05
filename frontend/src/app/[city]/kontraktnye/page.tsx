import React from "react";
import type { Metadata } from "next";
import { AiProcurementWorkbench } from "@/components/AiProcurementWorkbench";
import { resolveCity } from "@/lib/geoData";

interface ContractPartsPageProps {
  params: Promise<{ city: string }>;
}

export async function generateMetadata({ params }: ContractPartsPageProps): Promise<Metadata> {
  const { city } = await params;
  const meta = resolveCity(city);
  return {
    title: `Контрактные запчасти и дилерский сток ${meta.inCity} — с гарантией 30 дней | VIN.AI`,
    description: `Проверенные контрактные Б/У OEM-детали и дилерский дисконт ${meta.inCity}. 4 корзины сравнения, двухстадийный холд ЮKassa и экспресс-доставка.`,
  };
}

export default async function CityContractPartsPage({ params }: ContractPartsPageProps) {
  const { city } = await params;
  const meta = resolveCity(city);

  return (
    <AiProcurementWorkbench
      initialCity={meta.slug}
      initialCityName={`${meta.name} · Контрактные запчасти и сток`}
      initialVehicleType="passenger"
      initialVin="WBACR61090LJ98231"
      initialQuery="Контрактные и стоковые тормозные диски и колодки с гарантией"
    />
  );
}

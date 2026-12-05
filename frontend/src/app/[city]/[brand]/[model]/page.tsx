import React from "react";
import type { Metadata } from "next";
import { AiProcurementWorkbench } from "@/components/AiProcurementWorkbench";
import { POPULAR_MODELS, resolveCity } from "@/lib/geoData";
import type { VehicleType } from "@/lib/types";

interface BrandModelPageProps {
  params: Promise<{ city: string; brand: string; model: string }>;
}

export async function generateMetadata({ params }: BrandModelPageProps): Promise<Metadata> {
  const { city, brand, model } = await params;
  const meta = resolveCity(city);
  return {
    title: `Запчасти ${brand.toUpperCase()} ${model.toUpperCase()} ${meta.inCity} — VIN.AI`,
    description: `Подбор OEM-деталей и проверенных аналогов для ${brand} ${model} ${meta.inCity} через ИИ-агента VIN.AI и ЮKassa.`,
  };
}

export default async function BrandModelPage({ params }: BrandModelPageProps) {
  const { city, brand, model } = await params;
  const meta = resolveCity(city);
  const found = POPULAR_MODELS.find(
    (m) => m.brand === brand.toLowerCase() && m.model === model.toLowerCase()
  );
  const vtype: VehicleType =
    found?.segment ||
    (["sitrak", "kamaz", "shacman", "faw", "dongfeng", "howo", "volvo"].includes(brand.toLowerCase())
      ? "truck"
      : brand.toLowerCase() === "gazel"
      ? "lcv"
      : ["honda", "yamaha"].includes(brand.toLowerCase())
      ? "moto"
      : "passenger");

  return (
    <AiProcurementWorkbench
      initialCity={meta.slug}
      initialCityName={`${meta.name} · ${found ? `${found.brandName} ${found.modelName}` : `${brand} ${model}`}`}
      initialVehicleType={vtype}
      initialVin={found?.vin || ""}
      initialQuery={`Подбор ТО и расходников для ${found ? `${found.brandName} ${found.modelName}` : `${brand} ${model}`}`}
    />
  );
}

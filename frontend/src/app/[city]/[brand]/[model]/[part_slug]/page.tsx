import React from "react";
import type { Metadata } from "next";
import { AiProcurementWorkbench } from "@/components/AiProcurementWorkbench";
import { PART_SLUGS, POPULAR_MODELS, resolveCity } from "@/lib/geoData";
import type { VehicleType } from "@/lib/types";

interface PartPageProps {
  params: Promise<{ city: string; brand: string; model: string; part_slug: string }>;
}

export async function generateMetadata({ params }: PartPageProps): Promise<Metadata> {
  const { city, brand, model, part_slug } = await params;
  const meta = resolveCity(city);
  const partMeta = PART_SLUGS.find((p) => p.slug === part_slug);
  return {
    title: `${partMeta?.title || part_slug} на ${brand.toUpperCase()} ${model.toUpperCase()} ${meta.inCity} | VIN.AI`,
    description: `4 корзины (Контракт/Сток, Бюджет, Оптимум, Оригинал) и быстрая доставка ${meta.inCity} с оплатой через ЮKassa.`,
  };
}

export default async function BrandModelPartPage({ params }: PartPageProps) {
  const { city, brand, model, part_slug } = await params;
  const meta = resolveCity(city);
  const found = POPULAR_MODELS.find(
    (m) => m.brand === brand.toLowerCase() && m.model === model.toLowerCase()
  );
  const partMeta = PART_SLUGS.find((p) => p.slug === part_slug);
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
      initialCityName={`${meta.name} · ${found?.brandName || brand} ${found?.modelName || model}`}
      initialVehicleType={vtype}
      initialVin={found?.vin || ""}
      initialQuery={partMeta?.query || `Подбор ${part_slug} на ${brand} ${model}`}
    />
  );
}

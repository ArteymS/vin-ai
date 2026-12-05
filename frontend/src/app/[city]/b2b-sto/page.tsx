import React from "react";
import type { Metadata } from "next";
import { B2bCabinetClient } from "@/components/B2bCabinetClient";
import { resolveCity } from "@/lib/geoData";

interface CityB2bPageProps {
  params: Promise<{ city: string }>;
}

export async function generateMetadata({ params }: CityB2bPageProps): Promise<Metadata> {
  const { city } = await params;
  const meta = resolveCity(city);
  return {
    title: `Снабжение СТО и автопарков ${meta.inCity} (B2B) — VIN.AI`,
    description: `Одно окно оптовых поставщиков, ЭДО и экспресс-доставка к подъёмнику СТО ${meta.inCity}.`,
  };
}

export default async function CityB2bStoPage({ params }: CityB2bPageProps) {
  const { city } = await params;
  const meta = resolveCity(city);
  return <B2bCabinetClient cityName={meta.name} citySlug={meta.slug} />;
}

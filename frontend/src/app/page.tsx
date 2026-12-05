import React from "react";
import { AiProcurementWorkbench } from "@/components/AiProcurementWorkbench";
import type { ProfileType, VehicleType } from "@/lib/types";

interface HomePageProps {
  searchParams: Promise<{
    vin?: string;
    q?: string;
    segment?: string;
    profile?: string;
    demo?: string;
  }>;
}

export default async function HomePage({ searchParams }: HomePageProps) {
  const sp = await searchParams;
  const vtype = (["passenger", "truck", "lcv", "moto"].includes(sp.segment || "")
    ? sp.segment
    : "passenger") as VehicleType;
  const profile = (sp.profile === "b2b" ? "b2b" : "b2c") as ProfileType;

  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "SoftwareApplication",
    name: "VIN.AI",
    applicationCategory: "AutomotiveBusiness",
    operatingSystem: "Web, PWA, Android, iOS",
    description:
      "Интеллектуальная платформа подбора и заказа автозапчастей по VIN/Frame, фото СТС и голосу с поддержкой MCP и ЮKassa.",
  };

  return (
    <>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }}
      />
      <AiProcurementWorkbench
        initialCity="moskva"
        initialCityName="Москва"
        initialVehicleType={vtype}
        initialProfileType={profile}
        initialQuery={sp.q || ""}
        initialVin={sp.vin || ""}
        autoRunDemo={sp.demo}
      />
    </>
  );
}

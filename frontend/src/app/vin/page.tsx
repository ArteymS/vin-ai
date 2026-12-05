import React from "react";
import type { Metadata } from "next";
import { AiProcurementWorkbench } from "@/components/AiProcurementWorkbench";

export const metadata: Metadata = {
  title: "Подбор запчастей по VIN коду, Frame и Госномеру РФ — ИИ-каталог VIN.AI",
  description:
    "Бесплатная расшифровка 17-значного VIN, японского Frame и госномера РФ (Автокод / Laximo / TecDoc). Сравнение 4 корзин (Контракт, Бюджет, Оптимум, Оригинал) за 10 секунд.",
};

export default function VinLookupLandingPage() {
  const faqJsonLd = {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: [
      {
        "@type": "Question",
        name: "Как подобрать запчасти по VIN, Frame или госномеру в VIN.AI?",
        acceptedAnswer: {
          "@type": "Answer",
          text: "Введите 17-значный VIN, праворульный Frame или госномер РФ (например К412МР799), либо загрузите фото СТС/ПТС. ИИ-агент расшифрует комплектацию через MCP и соберёт 4 готовые корзины.",
        },
      },
      {
        "@type": "Question",
        name: "Как работает оплата через ЮKassa с защитой от отказа склада?",
        acceptedAnswer: {
          "@type": "Answer",
          text: "При двухстадийной оплате сумма сначала холдируется (waiting_for_capture), затем агент бронирует деталь у поставщика и только после подтверждения списывает средства.",
        },
      },
    ],
  };

  return (
    <>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(faqJsonLd) }}
      />
      <AiProcurementWorkbench
        initialCity="moskva"
        initialCityName="Подбор по VIN, Frame и Госномеру РФ"
      />
    </>
  );
}

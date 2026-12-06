import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Политика возврата, обмена и гарантии — ООО «ВИН.АИ Маркет» | VIN.AI",
  description:
    "Условия возврата новых и контрактных автозапчастей, порядок гарантийного возврата по заказ-наряду СТО и сроки возврата оплаты через ЮKassa.",
};

export default function ReturnsPolicyPage() {
  return (
    <article className="vin-card mx-auto max-w-4xl space-y-5 p-6 text-sm leading-relaxed text-vin-text sm:p-8">
      <div className="border-b border-subtle pb-4">
        <span className="rounded-full bg-emerald-500/15 px-3 py-1 text-xs font-semibold text-emerald-300">
          Возврат и гарантия · Ст. 26.1 ЗоЗПП РФ
        </span>
        <h1 className="mt-3 text-2xl font-bold sm:text-3xl">
          Политика возврата, обмена и гарантии (VIN.AI)
        </h1>
        <p className="mt-1 text-xs text-vin-muted">
          Продавец: ООО «ВИН.АИ Маркет» (платформа VIN.AI)
        </p>
      </div>

      <section className="space-y-2">
        <h2 className="text-base font-bold text-sky-300">1. Возврат нового товара надлежащего качества (7 дней)</h2>
        <p className="text-vin-muted">
          Покупатель-физлицо (B2C) может вернуть новый товар надлежащего качества в течение <b className="text-vin-text">7 календарных дней</b> после получения (или отказаться в любой момент до передачи), если деталь не устанавливалась, отсутствуют следы монтажа и полностью сохранены заводская упаковка, пломбы и коды «Честный ЗНАК».
        </p>
        <p className="text-xs text-vin-muted">
          Исключения: масла и техжидкости со вскрытой пломбой, электрические детали со вскрытой герметичной упаковкой (кроме брака), а также позиции индивидуального зарубежного заказа.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="text-base font-bold text-sky-300">2. Контрактные детали (30 дней на проверку)</h2>
        <p className="text-vin-muted">
          Для корзины «Контракт / Сток» действует проверочный срок <b className="text-vin-text">30 календарных дней</b> при сохранении маркировочных пломб поставщика.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="text-base font-bold text-sky-300">3. Брак, пересорт и возврат денег через ЮKassa</h2>
        <ul className="list-disc space-y-1 pl-5 text-vin-muted">
          <li>При выявлении брака после установки на СТО предоставляются заказ-наряд (с VIN и пробегом), акт дефектовки СТО и копия сертификата сервиса.</li>
          <li>При отмене двухстадийного холда (<code className="font-mono text-sky-300">waiting_for_capture</code>) средства разблокируются автоматически без ожидания банковского возврата.</li>
          <li>При возврате оплаченного заказа деньги перечисляются через ЮKassa на ту же карту или счёт СБП в срок до <b className="text-vin-text">10 календарных дней</b>.</li>
        </ul>
      </section>

      <div className="flex flex-wrap gap-3 pt-2 text-xs">
        <Link href="/orders" className="rounded-lg bg-vin-accent px-4 py-2 font-semibold text-slate-950">
          Оформить возврат в «Заказах»
        </Link>
        <Link href="/legal/oferta" className="rounded-lg border border-subtle bg-[#162442] px-3 py-2 text-sky-300">
          ← Публичная оферта
        </Link>
      </div>
    </article>
  );
}

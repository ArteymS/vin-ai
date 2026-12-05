import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Публичная оферта — ИП Шатрова Виктория Игоревна | VIN.AI",
  description:
    "Публичная оферта на дистанционную куплю-продажу автозапчастей на платформе VIN.AI (ИП Шатрова Виктория Игоревна, УСН Доходы минус расходы).",
};

export default function OfertaPage() {
  return (
    <article className="vin-card mx-auto max-w-4xl space-y-5 p-6 text-sm leading-relaxed text-vin-text sm:p-8">
      <div className="border-b border-subtle pb-4">
        <span className="rounded-full bg-sky-500/15 px-3 py-1 text-xs font-semibold text-sky-300">
          Юридический документ · Редакция от 27.11.2026
        </span>
        <h1 className="mt-3 text-2xl font-bold sm:text-3xl">
          Публичная оферта на куплю-продажу автозапчастей (VIN.AI)
        </h1>
        <p className="mt-1 text-xs text-vin-muted">
          Продавец: Индивидуальный предприниматель Шатрова Виктория Игоревна · УСН «Доходы минус расходы» + НДС 5% (п. 8 ст. 164 НК РФ)
        </p>
      </div>

      <section className="space-y-2">
        <h2 className="text-base font-bold text-sky-300">1. Общие положения и акцепт</h2>
        <p className="text-vin-muted">
          Настоящий документ является официальным предложением (публичной офертой) ИП Шатровой Виктории Игоревны (далее — «Продавец») заключить договор купли-продажи автозапчастей, расходников и сопутствующих товаров дистанционным способом с физическим лицом (B2C) или организацией/ИП/СТО (B2B). Акцептом оферты считается оформление заказа и подтверждение оплаты через платёжный сервис ЮKassa (ООО НКО «ЮМани»).
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="text-base font-bold text-sky-300">2. Категории подбираемых товаров (4 корзины)</h2>
        <ul className="list-disc space-y-1 pl-5 text-vin-muted">
          <li><b className="text-vin-text">«Оригинал»</b> — новые заводские OEM-детали.</li>
          <li><b className="text-vin-text">«Оптимум»</b> — новые сертифицированные аналоги уровня конвейерных поставщиков (Tier-1 OES).</li>
          <li><b className="text-vin-text">«Бюджет»</b> — проверенные аналоги и линейка СТМ VIN.AI ProLine.</li>
          <li><b className="text-vin-text">«Контракт / Сток»</b> — проверенные бывшие в употреблении OEM-узлы с авторазбора и неликвидные дилерские остатки с проверочным сроком 30 календарных дней (ст. 18 ЗоЗПП, п. 28 Правил № 2463).</li>
        </ul>
      </section>

      <section className="space-y-2">
        <h2 className="text-base font-bold text-sky-300">3. Порядок оплаты через ЮKassa и 54-ФЗ</h2>
        <p className="text-vin-muted">
          Оплата принимается в рублях РФ (в том числе НДС 5% на основании п. 8 ст. 164 НК РФ; для B2B-покупателей на ОСНО выделенный НДС 5% в УПД ЭДО принимается к вычету) через СБП QR, банковские карты РФ, сервис «По частям» (4 равных платежа), по B2B-счёту или по платёжной ссылке мастера СТО (B2B2C). При включении двухстадийной оплаты средства временно замораживаются (холд <code className="font-mono text-sky-300">waiting_for_capture</code>) и списываются только после подтверждения резерва складом поставщика; при отказе склада холд снимается автоматически. Фискальный чек по 54-ФЗ (<code className="font-mono text-sky-300">vat_code=7</code>) направляется на email или телефон Покупателя.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="text-base font-bold text-sky-300">4. Автоподписка на ТО и отмена</h2>
        <p className="text-vin-muted">
          При добровольном подключении автоподписки ЮKassa (<code className="font-mono text-sky-300">save_payment_method</code>) Покупатель разрешает периодическое пополнение расходников ТО по выбранному графику. Отключить автоподписку или поставить на паузу можно в любой момент в разделе <Link href="/garage" className="text-sky-300 underline">«Мой гараж»</Link>.
        </p>
      </section>

      <section className="space-y-2 rounded-xl border border-subtle bg-[#0A1120] p-4 text-xs">
        <h2 className="text-sm font-bold text-vin-text">5. Реквизиты Продавца</h2>
        <p className="text-vin-muted">ИП Шатрова Виктория Игоревна · УСН «Доходы минус расходы»</p>
        <p className="text-vin-muted">ИНН: [ЗАПОЛНИТЬ: ИНН] · ОГРНИП: [ЗАПОЛНИТЬ: ОГРНИП]</p>
        <p className="text-vin-muted">Р/С: [ЗАПОЛНИТЬ: Расчётный счёт] · Email: [ЗАПОЛНИТЬ: support@ваш-домен.ru]</p>
        <p className="pt-1 text-vin-muted">
          Исходный шаблон для редактирования перед публикацией: <code className="font-mono text-sky-300">docs/legal/OFERTA_IP_SHATROVA.md</code>
        </p>
      </section>

      <div className="flex flex-wrap gap-3 pt-2 text-xs">
        <Link href="/legal/returns" className="rounded-lg border border-subtle bg-[#162442] px-3 py-2 text-sky-300 hover:border-sky-400">
          Перейти к Политике возврата и гарантии →
        </Link>
        <Link href="/legal/privacy" className="rounded-lg border border-subtle bg-[#162442] px-3 py-2 text-sky-300 hover:border-sky-400">
          Политика 152-ФЗ →
        </Link>
      </div>
    </article>
  );
}

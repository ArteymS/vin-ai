import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Политика конфиденциальности (152-ФЗ) — ООО «ВИН.АИ Маркет» | VIN.AI",
  description: "Политика обработки персональных данных пользователей платформы VIN.AI по 152-ФЗ.",
};

export default function PrivacyPolicyPage() {
  return (
    <article className="vin-card mx-auto max-w-4xl space-y-5 p-6 text-sm leading-relaxed text-vin-text sm:p-8">
      <div className="border-b border-subtle pb-4">
        <span className="rounded-full bg-sky-500/15 px-3 py-1 text-xs font-semibold text-sky-300">
          152-ФЗ · Защита данных
        </span>
        <h1 className="mt-3 text-2xl font-bold sm:text-3xl">
          Политика обработки персональных данных (VIN.AI)
        </h1>
        <p className="mt-1 text-xs text-vin-muted">
          Оператор: ООО «ВИН.АИ Маркет» (платформа VIN.AI)
        </p>
      </div>

      <section className="space-y-2 text-vin-muted">
        <p>
          1. Оператор обрабатывает телефон, email, VIN/Frame, госномер, фото СТС/заказ-наряда и реквизиты B2B исключительно для подбора автозапчастей, исполнения договоров купли-продажи, фискализации чеков 54-ФЗ и организации доставки.
        </p>
        <p>
          2. Данные банковских карт на серверах VIN.AI не хранятся — все платёжные операции проходят на защищённой стороне ООО НКО «ЮМани» (ЮKassa) по стандарту PCI DSS.
        </p>
        <p>
          3. Пользователь может запросить удаление данных или отключение автоподписки, направив обращение на <code className="font-mono text-sky-300">[ЗАПОЛНИТЬ: support@ваш-домен.ru]</code>.
        </p>
      </section>

      <div className="pt-2 text-xs">
        <Link href="/legal/oferta" className="text-sky-300 underline">
          Публичная оферта
        </Link>{" "}
        ·{" "}
        <Link href="/legal/returns" className="text-sky-300 underline">
          Политика возврата
        </Link>
      </div>
    </article>
  );
}

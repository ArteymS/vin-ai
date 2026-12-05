import Link from "next/link";
import { ShieldCheck } from "lucide-react";

export function Footer() {
  return (
    <footer className="mt-10 border-t border-subtle bg-[#0A1120]/95">
      <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
          <div className="space-y-1 text-xs text-vin-muted">
            <div className="flex items-center gap-2 font-semibold text-vin-text">
              <ShieldCheck className="h-4 w-4 text-vin-accent-bright" />
              <span>VIN.AI · Продавец: ИП Шатрова Виктория Игоревна</span>
            </div>
            <p>
              УСН «Доходы минус расходы» + НДС 5% · Оплата через ЮKassa (СБП, карты Мир, По частям, B2B-счёт с УПД ЭДО, чек 54-ФЗ)
            </p>
            <p className="text-[11px] text-slate-500">
              ИНН / ОГРНИП и контактный адрес публикуются в разделе реквизитов при привязке домена.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-4 text-xs font-medium text-vin-metallic">
            <Link href="/vin" className="hover:text-vin-accent-bright">
              Подбор по VIN и Госномеру
            </Link>
            <Link href="/legal/oferta" className="hover:text-vin-accent-bright">
              Публичная оферта
            </Link>
            <Link href="/legal/returns" className="hover:text-vin-accent-bright">
              Возврат и гарантия
            </Link>
            <Link href="/legal/privacy" className="hover:text-vin-accent-bright">
              Политика 152-ФЗ
            </Link>
          </div>
        </div>
      </div>
    </footer>
  );
}

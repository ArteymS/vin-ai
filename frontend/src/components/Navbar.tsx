"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  Building2,
  Car,
  Cpu,
  PackageCheck,
  ShoppingCart,
  Smartphone,
  Sparkles,
} from "lucide-react";
import { useStoreCart } from "@/lib/store-cart";
import { CitySelector } from "./CitySelector";

const NAV_ITEMS = [
  { href: "/", label: "AI-Подбор", shortLabel: "Подбор", icon: Sparkles },
  { href: "/garage", label: "Гараж / Парк", shortLabel: "Гараж", icon: Car },
  { href: "/orders", label: "Заказы", shortLabel: "Заказы", icon: PackageCheck },
  { href: "/b2b", label: "СТО и Парки", shortLabel: "B2B", icon: Building2 },
  { href: "/channels", label: "Боты & PWA", shortLabel: "Каналы", icon: Smartphone },
  { href: "/analytics", label: "Аналитика", shortLabel: "Метрики", icon: BarChart3 },
];

export function Navbar() {
  const pathname = usePathname();
  const { totalCount, totalRub, openCart } = useStoreCart();
  const [health, setHealth] = useState<{
    ok: boolean;
    toolsCount: number;
    yookassaMode: string;
    llmProvider: string;
  } | null>(null);

  useEffect(() => {
    fetch("/api/v1/health")
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (d && d.status === "ok") {
          setHealth({
            ok: true,
            toolsCount: Number(d.mcp_tools_count || 23),
            yookassaMode: String(d.yookassa_mode || "sandbox"),
            llmProvider: String(d.llm_provider || "deterministic"),
          });
        } else {
          setHealth({ ok: false, toolsCount: 0, yookassaMode: "offline", llmProvider: "none" });
        }
      })
      .catch(() =>
        setHealth({ ok: false, toolsCount: 0, yookassaMode: "offline", llmProvider: "none" })
      );
  }, []);

  return (
    <>
      <header className="sticky top-0 z-40 border-b border-subtle bg-[#0A1120]/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-sky-400/40 bg-sky-500/15 shadow-vin-glow">
              <Cpu className="h-5 w-5 text-vin-accent-bright" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-base font-bold tracking-tight text-vin-text">
                  VIN<span className="text-vin-accent-bright">.AI</span>
                </span>
                <span className="hidden rounded-full border border-sky-400/30 bg-sky-500/10 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-sky-300 sm:inline-block">
                  MCP + ЮKassa
                </span>
              </div>
              <p className="hidden text-[11px] text-vin-muted sm:block">
                ИИ-снабженец · Легковые · Грузовые · Мото
              </p>
            </div>
          </Link>

          <nav className="hidden items-center gap-1 lg:flex">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active =
                item.href === "/"
                  ? pathname === "/"
                  : pathname.startsWith(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-medium transition ${
                    active
                      ? "bg-sky-500/15 text-vin-accent-bright ring-1 ring-sky-400/35"
                      : "text-vin-muted hover:bg-[#111C33] hover:text-vin-text"
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </nav>

          <div className="flex items-center gap-2">
            <CitySelector />
            <button
              type="button"
              onClick={openCart}
              className="relative inline-flex items-center gap-1.5 rounded-xl border border-sky-400/40 bg-sky-500/15 px-3 py-1.5 text-xs font-semibold text-vin-text transition hover:bg-vin-accent hover:text-slate-950"
              aria-label="Открыть корзину магазина"
            >
              <ShoppingCart className="h-4 w-4 text-vin-accent-bright" />
              <span className="hidden sm:inline">
                {totalCount > 0 ? `${totalRub.toLocaleString("ru-RU")} ₽` : "Корзина"}
              </span>
              {totalCount > 0 ? (
                <span className="inline-flex h-4 min-w-[16px] items-center justify-center rounded-full bg-vin-success px-1 text-[10px] font-bold text-slate-950">
                  {totalCount}
                </span>
              ) : null}
            </button>
            {health && !health.ok ? (
              <span className="hidden items-center gap-1.5 rounded-full border border-red-500/40 bg-red-500/10 px-2.5 py-1 text-xs font-medium text-red-300 sm:inline-flex">
                <span className="h-2 w-2 rounded-full bg-red-400" />
                API Offline
              </span>
            ) : (
              <span
                title={
                  health
                    ? `ЮKassa: ${health.yookassaMode} · LLM: ${health.llmProvider}`
                    : "Проверка MCP-шлюза..."
                }
                className="hidden items-center gap-1.5 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 text-xs font-medium text-emerald-300 sm:inline-flex"
              >
                <span className="h-2 w-2 rounded-full bg-vin-success animate-pulse" />
                {health
                  ? `${health.toolsCount} MCP · ${
                      health.yookassaMode === "official-mcp"
                        ? "Live MCP"
                        : health.yookassaMode === "live-api-v3"
                        ? "API v3"
                        : "Sandbox"
                    }`
                  : "MCP Online"}
              </span>
            )}
          </div>
        </div>
      </header>

      {/* Mobile bottom touch navigation bar */}
      <nav className="fixed bottom-0 left-0 right-0 z-40 grid grid-cols-6 border-t border-subtle bg-[#0A1120]/95 backdrop-blur-md lg:hidden">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active =
            item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex flex-col items-center justify-center gap-1 py-2.5 text-[10px] font-medium transition ${
                active ? "text-vin-accent-bright" : "text-vin-muted"
              }`}
            >
              <Icon className="h-4 w-4" />
              <span>{item.shortLabel}</span>
            </Link>
          );
        })}
      </nav>
    </>
  );
}

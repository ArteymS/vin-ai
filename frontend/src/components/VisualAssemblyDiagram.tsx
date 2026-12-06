"use client";

import React, { useMemo, useState } from "react";
import { ChevronDown, ChevronUp, Layers, Search, ShoppingCart, Wrench } from "lucide-react";
import type { CartBundle, CartItemLine, VehicleType } from "@/lib/types";

interface HotspotNode {
  id: number;
  label: string;
  oemHint: string;
  queryText: string;
  keywords: string[];
  cx: number;
  cy: number;
}

interface AssemblyTab {
  id: "brakes" | "engine_to" | "suspension" | "pneumo";
  title: string;
  subtitle: string;
  nodes: HotspotNode[];
}

const ASSEMBLY_TABS: AssemblyTab[] = [
  {
    id: "brakes",
    title: "Тормозной узел",
    subtitle: "Передняя ось · Диск, суппорт, колодки, датчик износа",
    nodes: [
      {
        id: 1,
        label: "Тормозной диск вентилируемый",
        oemHint: "Передний 280–348 мм",
        queryText: "передние тормозные диски",
        keywords: ["диск"],
        cx: 155,
        cy: 118,
      },
      {
        id: 2,
        label: "Колодки тормозные передние",
        oemHint: "Комплект 4 шт. на ось",
        queryText: "передние тормозные колодки",
        keywords: ["колод"],
        cx: 268,
        cy: 92,
      },
      {
        id: 3,
        label: "Датчик износа и смазка суппорта",
        oemHint: "Комплект монтажный + медная/MC-1600",
        queryText: "тормозные колодки и датчик износа",
        keywords: ["датчик", "смазк"],
        cx: 295,
        cy: 162,
      },
      {
        id: 4,
        label: "Суппорт / ремкомплект скобы",
        oemHint: "Core Trade-In допустим",
        queryText: "передние диски и колодки тормозные",
        keywords: ["суппорт", "диск"],
        cx: 95,
        cy: 72,
      },
    ],
  },
  {
    id: "engine_to",
    title: "Двигатель и ТО",
    subtitle: "Масляный контур, воздух, салон и система зажигания",
    nodes: [
      {
        id: 1,
        label: "Масляный фильтр + шайба пробки",
        oemHint: "С заменой каждые 10 000 км",
        queryText: "масляный фильтр и масло ТО",
        keywords: ["масл", "фильтр"],
        cx: 120,
        cy: 145,
      },
      {
        id: 2,
        label: "Воздушный фильтр двигателя",
        oemHint: "Корпус впуска",
        queryText: "воздушный фильтр",
        keywords: ["воздуш"],
        cx: 255,
        cy: 70,
      },
      {
        id: 3,
        label: "Свечи зажигания Iridium (4 шт.)",
        oemHint: "Рекомендация при P0300–P0304",
        queryText: "свечи зажигания",
        keywords: ["свеч"],
        cx: 190,
        cy: 62,
      },
      {
        id: 4,
        label: "Фильтр салона угольный",
        oemHint: "Защита испарителя климата",
        queryText: "угольный фильтр салона",
        keywords: ["салон"],
        cx: 318,
        cy: 148,
      },
    ],
  },
  {
    id: "suspension",
    title: "Подвеска",
    subtitle: "Передняя стойка МакФерсон, стабилизатор, рычаг",
    nodes: [
      {
        id: 1,
        label: "Стойки стабилизатора + втулки",
        oemHint: "Стук на кочках",
        queryText: "стойки стабилизатора передние и втулки",
        keywords: ["стойк", "стабилиз"],
        cx: 195,
        cy: 125,
      },
      {
        id: 2,
        label: "Амортизатор / опора стойки",
        oemHint: "Пара на ось",
        queryText: "стойки амортизаторы подвеска",
        keywords: ["амортиз", "стойк"],
        cx: 122,
        cy: 74,
      },
      {
        id: 3,
        label: "Нижний рычаг / шаровая опора",
        oemHint: "Core Trade-In / переборка",
        queryText: "подвеска рычаги и стойки",
        keywords: ["рычаг", "подвеск"],
        cx: 270,
        cy: 162,
      },
      {
        id: 4,
        label: "Развал-схождение после ремонта",
        oemHint: "Партнёрское СТО · 0.6 н/ч",
        queryText: "стойки стабилизатора передние",
        keywords: ["подвеск", "стойк"],
        cx: 325,
        cy: 112,
      },
    ],
  },
  {
    id: "pneumo",
    title: "Пневмосистема и оси",
    subtitle: "Тягачи и прицепы SAF / WABCO / Knorr-Bremse",
    nodes: [
      {
        id: 1,
        label: "Патрон осушителя WABCO / Knorr",
        oemHint: "Защита от конденсата и замерзания",
        queryText: "осушитель WABCO пневмосистема",
        keywords: ["осушит", "wabco", "knorr"],
        cx: 115,
        cy: 95,
      },
      {
        id: 2,
        label: "Колодки дисковые на ось SAF BI9",
        oemHint: "Комплект с датчиками",
        queryText: "колодки на ось SAF",
        keywords: ["saf", "колод"],
        cx: 220,
        cy: 145,
      },
      {
        id: 3,
        label: "Пневморессора (подушка) подвески",
        oemHint: "Крупногабарит · ТК / доставка в рейс",
        queryText: "пневморессоры полуприцепа",
        keywords: ["пневморесс"],
        cx: 300,
        cy: 88,
      },
      {
        id: 4,
        label: "Фильтр-сепаратор / ТО тягача",
        oemHint: "Двигатели MC13 / Камминз / ЯМЗ",
        queryText: "фильтр масляный и осушитель ТО",
        keywords: ["фильтр", "осушит"],
        cx: 155,
        cy: 165,
      },
    ],
  },
];

interface VisualAssemblyDiagramProps {
  vehicleType: VehicleType;
  vehicleLabel?: string | null;
  carts: CartBundle[];
  onSelectHotspotQuery: (partQuery: string) => void;
  onAddMatchedItem: (item: CartItemLine) => void;
}

export function VisualAssemblyDiagram({
  vehicleType,
  vehicleLabel,
  carts,
  onSelectHotspotQuery,
  onAddMatchedItem,
}: VisualAssemblyDiagramProps) {
  const [expanded, setExpanded] = useState(true);
  const [activeTab, setActiveTab] = useState<AssemblyTab["id"]>(() =>
    vehicleType === "truck" ? "pneumo" : "brakes"
  );
  const [selectedNodeId, setSelectedNodeId] = useState<number>(1);

  const tab = ASSEMBLY_TABS.find((t) => t.id === activeTab) || ASSEMBLY_TABS[0];
  const activeNode = tab.nodes.find((n) => n.id === selectedNodeId) || tab.nodes[0];

  const matchedItem = useMemo(() => {
    const optCart = carts.find((c) => c.tier === "optimum") || carts[0];
    if (!optCart) return null;
    return (
      optCart.items.find((line) =>
        activeNode.keywords.some((kw) => line.name.toLowerCase().includes(kw))
      ) || null
    );
  }, [carts, activeNode]);

  return (
    <section className="vin-card p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-sky-500/15 text-sky-300">
            <Layers className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-vin-text sm:text-base">
              Интерактивная взрыв-схема узла (как в PartsTech / EPC)
            </h2>
            <p className="text-[11px] text-vin-muted">
              Нажмите на точку ①–④ на схеме{vehicleLabel ? ` для ${vehicleLabel}` : ""}, чтобы сразу подобрать деталь или добавить её из расчёта
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setExpanded((e) => !e)}
          className="inline-flex items-center gap-1 rounded-lg border border-subtle bg-[#0A1120] px-2.5 py-1 text-xs text-vin-muted hover:text-vin-text"
        >
          <span>{expanded ? "Свернуть схему" : "Открыть схему"}</span>
          {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
        </button>
      </div>

      {expanded ? (
        <div className="mt-4 space-y-3">
          <div className="flex flex-wrap gap-1.5">
            {ASSEMBLY_TABS.map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => {
                  setActiveTab(t.id);
                  setSelectedNodeId(1);
                }}
                className={`rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${
                  activeTab === t.id
                    ? "border-sky-400 bg-sky-500/20 text-sky-200"
                    : "border-subtle bg-[#0A1120] text-vin-muted hover:text-vin-text"
                }`}
              >
                {t.title}
              </button>
            ))}
          </div>

          <div className="grid gap-4 lg:grid-cols-12">
            {/* Exploded Schematic SVG */}
            <div className="lg:col-span-7 rounded-2xl border border-sky-400/25 bg-[#070D19] p-3">
              <div className="mb-2 flex items-center justify-between text-[11px] text-sky-300">
                <span className="font-semibold">{tab.title}</span>
                <span className="text-vin-muted">{tab.subtitle}</span>
              </div>
              <svg viewBox="0 0 420 220" className="w-full h-auto select-none">
                <defs>
                  <pattern id="epcGrid" width="20" height="20" patternUnits="userSpaceOnUse">
                    <path d="M 20 0 L 0 0 0 20" fill="none" stroke="rgba(56,189,248,0.08)" strokeWidth="0.7" />
                  </pattern>
                </defs>
                <rect width="420" height="220" rx="10" fill="url(#epcGrid)" />

                {/* Schematic mechanical outlines matching active assembly */}
                {activeTab === "brakes" ? (
                  <g stroke="rgba(148,163,184,0.55)" strokeWidth="1.6" fill="rgba(22,36,66,0.45)">
                    <circle cx="155" cy="118" r="64" />
                    <circle cx="155" cy="118" r="44" strokeDasharray="4 3" />
                    <circle cx="155" cy="118" r="18" fill="#070D19" />
                    <rect x="242" y="64" width="56" height="58" rx="8" />
                    <rect x="74" y="48" width="44" height="44" rx="8" />
                    <path d="M 282 122 L 295 162 L 340 162" fill="none" stroke="#38BDF8" strokeDasharray="3 3" />
                  </g>
                ) : activeTab === "engine_to" ? (
                  <g stroke="rgba(148,163,184,0.55)" strokeWidth="1.6" fill="rgba(22,36,66,0.45)">
                    <rect x="95" y="45" width="190" height="120" rx="12" />
                    <rect x="102" y="122" width="38" height="46" rx="6" />
                    <rect x="228" y="52" width="56" height="36" rx="6" />
                    <line x1="168" y1="36" x2="168" y2="75" strokeWidth="3" />
                    <line x1="190" y1="36" x2="190" y2="75" strokeWidth="3" />
                    <line x1="212" y1="36" x2="212" y2="75" strokeWidth="3" />
                    <rect x="292" y="124" width="54" height="46" rx="6" />
                  </g>
                ) : activeTab === "suspension" ? (
                  <g stroke="rgba(148,163,184,0.55)" strokeWidth="1.6" fill="rgba(22,36,66,0.45)">
                    <rect x="104" y="42" width="36" height="96" rx="8" />
                    <path d="M 106 60 L 138 72 L 106 84 L 138 96 L 106 108" fill="none" />
                    <line x1="195" y1="68" x2="195" y2="165" strokeWidth="4" />
                    <path d="M 125 165 L 285 165 L 332 112" fill="none" strokeWidth="3" />
                    <circle cx="270" cy="162" r="14" />
                  </g>
                ) : (
                  <g stroke="rgba(148,163,184,0.55)" strokeWidth="1.6" fill="rgba(22,36,66,0.45)">
                    <rect x="92" y="58" width="46" height="68" rx="8" />
                    <circle cx="220" cy="145" r="46" />
                    <circle cx="220" cy="145" r="18" fill="#070D19" />
                    <rect x="278" y="56" width="44" height="62" rx="16" />
                    <rect x="132" y="145" width="42" height="38" rx="6" />
                  </g>
                )}

                {/* Exploded leader lines & clickable numbered hotspots */}
                {tab.nodes.map((node) => {
                  const active = node.id === activeNode.id;
                  return (
                    <g
                      key={node.id}
                      className="cursor-pointer"
                      onClick={() => setSelectedNodeId(node.id)}
                    >
                      <circle
                        cx={node.cx}
                        cy={node.cy}
                        r={active ? 18 : 13}
                        fill={active ? "rgba(56,189,248,0.28)" : "rgba(15,23,42,0.85)"}
                        stroke={active ? "#38BDF8" : "#64748B"}
                        strokeWidth={active ? 2.4 : 1.5}
                      />
                      <text
                        x={node.cx}
                        y={node.cy + 4}
                        textAnchor="middle"
                        fontSize="12"
                        fontWeight="700"
                        fill={active ? "#E0F2FE" : "#CBD5E1"}
                      >
                        {node.id}
                      </text>
                    </g>
                  );
                })}
              </svg>
            </div>

            {/* Interactive Legend & Matched Cart Item Action */}
            <div className="lg:col-span-5 flex flex-col justify-between gap-3">
              <div className="space-y-1.5">
                {tab.nodes.map((node) => {
                  const active = node.id === activeNode.id;
                  return (
                    <button
                      key={node.id}
                      type="button"
                      onClick={() => setSelectedNodeId(node.id)}
                      className={`flex w-full items-center justify-between gap-2 rounded-xl border px-3 py-2 text-left text-xs transition ${
                        active
                          ? "border-sky-400 bg-sky-500/15 text-vin-text"
                          : "border-subtle bg-[#0A1120] text-vin-muted hover:border-sky-400/40 hover:text-vin-text"
                      }`}
                    >
                      <div className="flex items-center gap-2 min-w-0">
                        <span
                          className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[11px] font-bold ${
                            active ? "bg-vin-accent text-slate-950" : "bg-[#162442] text-sky-300"
                          }`}
                        >
                          {node.id}
                        </span>
                        <div className="min-w-0">
                          <div className="truncate font-semibold">{node.label}</div>
                          <div className="truncate text-[10px] text-vin-muted">{node.oemHint}</div>
                        </div>
                      </div>
                    </button>
                  );
                })}
              </div>

              <div className="rounded-xl border border-sky-400/35 bg-[#111C33] p-3 text-xs space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold text-sky-200">
                    Точка #{activeNode.id}: {activeNode.label}
                  </span>
                  <Wrench className="h-3.5 w-3.5 shrink-0 text-sky-300" />
                </div>

                {matchedItem ? (
                  <div className="rounded-lg border border-emerald-500/35 bg-emerald-500/10 p-2 text-[11px]">
                    <div className="font-semibold text-emerald-200">
                      Найдено в текущем подборе: {matchedItem.brand} · {matchedItem.article}
                    </div>
                    <div className="mt-0.5 flex items-center justify-between text-emerald-100/85">
                      <span>OEM: {matchedItem.oem_number}</span>
                      <span className="font-bold">
                        {matchedItem.unit_price_rub.toLocaleString("ru-RU")} ₽
                      </span>
                    </div>
                  </div>
                ) : null}

                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => onSelectHotspotQuery(activeNode.queryText)}
                    className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-vin-accent px-3 py-2 text-xs font-semibold text-slate-950 hover:bg-vin-accent-bright"
                  >
                    <Search className="h-3.5 w-3.5" />
                    <span>Подобрать этот узел</span>
                  </button>
                  {matchedItem ? (
                    <button
                      type="button"
                      onClick={() => onAddMatchedItem(matchedItem)}
                      className="inline-flex items-center gap-1 rounded-lg border border-emerald-500/40 bg-emerald-500/15 px-3 py-2 text-xs font-semibold text-emerald-200 hover:bg-emerald-500/25"
                    >
                      <ShoppingCart className="h-3.5 w-3.5" />
                      <span>+ В корзину</span>
                    </button>
                  ) : null}
                </div>
              </div>
            </div>
          </div>
        </div>
      ) : null}
    </section>
  );
}

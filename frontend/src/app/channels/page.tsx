"use client";

import React, { useState } from "react";
import {
  Bot,
  ExternalLink,
  Loader2,
  MessageSquare,
  Send,
  Smartphone,
  Sparkles,
} from "lucide-react";
import { McpLiveInspector } from "@/components/McpLiveInspector";
import { QrMatrix } from "@/components/QrMatrix";

const BOTS = [
  {
    id: "max" as const,
    name: "MAX Мессенджер",
    handle: "@vin_ai_bot",
    url: "https://max.ru/vin_ai_bot",
    desc: "Фото СТС и заказ-нарядов, голосовые запросы, 4 корзины и мгновенная оплата ЮKassa СБП.",
    badge: "Официальный адаптер MAX",
  },
  {
    id: "telegram" as const,
    name: "Telegram + Mini App",
    handle: "@vin_ai_parts_bot",
    url: "https://t.me/vin_ai_parts_bot",
    desc: "Полноценный Telegram Mini App внутри чата, inline-корзины и пуш-статусы доставки.",
    badge: "Mini App Ready",
  },
  {
    id: "vk" as const,
    name: "ВКонтакте + VK Mini Apps",
    handle: "vk.com/vin_ai_parts",
    url: "https://vk.com/vin_ai_parts",
    desc: "Бот сообщества VK на Callback API + запуск VK Mini Apps и повтор заказа в 1 клик.",
    badge: "VK Callback + Mini App",
  },
];

export default function ChannelsPage() {
  const [simChannel, setSimChannel] = useState<"max" | "telegram" | "vk">("max");
  const [simMessage, setSimMessage] = useState("Нужно ТО-60000 на Kia Rio IV по фото СТС");
  const [simLoading, setSimLoading] = useState(false);
  const [simResponse, setSimResponse] = useState<Record<string, unknown> | null>(null);
  const [showRawJson, setShowRawJson] = useState(false);

  async function runSimulator() {
    setSimLoading(true);
    try {
      const res = await fetch("/api/v1/channels/simulate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          channel: simChannel,
          external_user_id: `${simChannel}_demo_42`,
          message: simMessage,
          vehicle_type: "passenger",
          profile_type: "b2c",
          city: "moskva",
          attachment_type: "sts_photo",
        }),
      });
      if (res.ok) {
        setSimResponse(await res.json());
      }
    } finally {
      setSimLoading(false);
    }
  }

  return (
    <div className="space-y-5">
      <section className="vin-card p-5 sm:p-6">
        <div className="inline-flex items-center gap-1.5 rounded-full border border-sky-400/30 bg-sky-500/10 px-3 py-1 text-xs font-medium text-sky-300">
          <Sparkles className="h-3.5 w-3.5" /> Единое ядро (API-First + Omnichannel)
        </div>
        <h1 className="mt-2 text-2xl font-bold text-vin-text sm:text-3xl">
          Боты (MAX, Telegram, ВКонтакте), PWA и мобильное API
        </h1>
        <p className="mt-1 text-sm text-vin-muted">
          Один <code className="font-mono text-sky-300">unified_user_id</code> синхронизирует гараж, диалоги, корзины и заказы ЮKassa между сайтом, мессенджерами и нативными приложениями Android / iOS.
        </p>
      </section>

      {/* Messenger Bot Cards with QR */}
      <section className="grid gap-4 lg:grid-cols-3">
        {BOTS.map((bot) => (
          <div key={bot.id} className="vin-card flex flex-col justify-between p-5">
            <div>
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 text-base font-bold text-vin-text">
                  <Bot className="h-4 w-4 text-vin-accent-bright" />
                  {bot.name}
                </span>
                <span className="rounded-full bg-sky-500/15 px-2 py-0.5 text-[10px] font-semibold text-sky-300">
                  {bot.badge}
                </span>
              </div>
              <p className="mt-2 text-xs leading-relaxed text-vin-muted">{bot.desc}</p>
              <div className="mt-4 flex justify-center">
                <QrMatrix seed={bot.url} size={120} label={bot.handle} />
              </div>
            </div>
            <a
              href={bot.url}
              target="_blank"
              rel="noreferrer"
              className="mt-4 flex items-center justify-center gap-1.5 rounded-xl border border-sky-400/35 bg-sky-500/10 py-2.5 text-xs font-semibold text-sky-300 transition hover:bg-vin-accent hover:text-slate-950"
            >
              <span>Открыть {bot.handle}</span>
              <ExternalLink className="h-3.5 w-3.5" />
            </a>
          </div>
        ))}
      </section>

      {/* Interactive Omnichannel Adapter Simulator */}
      <section className="vin-card-elevated p-5">
        <div className="flex items-center gap-2">
          <MessageSquare className="h-5 w-5 text-vin-accent-bright" />
          <h2 className="text-base font-bold text-vin-text">
            Интерактивный симулятор ботов MAX / Telegram / VK (живой вызов Omnichannel Gateway)
          </h2>
        </div>
        <div className="mt-3 flex flex-wrap gap-2">
          {(["max", "telegram", "vk"] as const).map((ch) => (
            <button
              key={ch}
              type="button"
              onClick={() => setSimChannel(ch)}
              className={`rounded-xl border px-3.5 py-1.5 text-xs font-semibold uppercase transition ${
                simChannel === ch
                  ? "border-sky-400 bg-vin-accent text-slate-950"
                  : "border-subtle bg-[#0A1120] text-vin-muted"
              }`}
            >
              {ch}
            </button>
          ))}
        </div>
        <div className="mt-3 flex flex-col gap-2 sm:flex-row">
          <input
            value={simMessage}
            onChange={(e) => setSimMessage(e.target.value)}
            className="flex-1 rounded-xl border border-subtle bg-[#0A1120] px-3.5 py-2.5 text-sm text-vin-text"
          />
          <button
            type="button"
            disabled={simLoading}
            onClick={runSimulator}
            className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-vin-accent px-4 py-2.5 text-sm font-semibold text-slate-950"
          >
            {simLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
            <span>Отправить в {simChannel.toUpperCase()}</span>
          </button>
        </div>

        {simResponse ? (
          <div className="mt-4 space-y-3">
            {/* Messenger Chat Bubble Preview */}
            <div className="rounded-2xl border border-sky-400/30 bg-[#0A1120] p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-subtle pb-2 text-xs">
                <span className="font-bold text-sky-300">
                  Канал: {String(simResponse.platform || simChannel.toUpperCase())} ·{" "}
                  <code className="font-mono text-emerald-300">
                    {String(simResponse.unified_user_id || "usr_demo")}
                  </code>
                </span>
                <button
                  type="button"
                  onClick={() => setShowRawJson((v) => !v)}
                  className="rounded-lg border border-subtle bg-[#111C33] px-2.5 py-1 text-[11px] text-vin-muted hover:text-vin-text"
                >
                  {showRawJson ? "Скрыть JSON" : "Показать сырой JSON"}
                </button>
              </div>

              {/* User bubble */}
              <div className="flex justify-end">
                <div className="max-w-lg rounded-2xl rounded-tr-sm bg-sky-500/20 px-3.5 py-2 text-xs text-vin-text">
                  {simMessage}
                </div>
              </div>

              {/* Bot bubble */}
              <div className="flex justify-start">
                <div className="max-w-2xl space-y-2.5 rounded-2xl rounded-tl-sm border border-subtle bg-[#162442] px-4 py-3 text-xs text-vin-text">
                  <div className="whitespace-pre-line leading-relaxed">
                    {String(
                      (simResponse.max_api_payload as Record<string, unknown> | undefined)?.text ||
                        simResponse.text ||
                        "Ответ сформирован через Omnichannel Gateway"
                    )
                      .replace(/\*\*/g, "")
                      .replace(/`/g, "")}
                  </div>
                  {(() => {
                    const maxPayload = simResponse.max_api_payload as
                      | { attachments?: Array<{ payload?: { buttons?: Array<Array<{ text?: string; url?: string }>> } }> }
                      | undefined;
                    const maxBtns = maxPayload?.attachments?.[0]?.payload?.buttons?.flat() || [];
                    const tgReply = simResponse.inline_keyboard as Array<Array<{ text?: string }>> | undefined;
                    const tgBtns = tgReply?.flat() || [];
                    const allBtns = maxBtns.length > 0 ? maxBtns : tgBtns;
                    if (allBtns.length === 0) return null;
                    return (
                      <div className="grid gap-1.5 pt-1 sm:grid-cols-2">
                        {allBtns.slice(0, 4).map((b, i) => (
                          <div
                            key={i}
                            className="rounded-lg border border-sky-400/35 bg-[#0A1120] px-2.5 py-1.5 text-center text-[11px] font-semibold text-sky-300"
                          >
                            {b.text}
                          </div>
                        ))}
                      </div>
                    );
                  })()}
                </div>
              </div>
            </div>

            {showRawJson ? (
              <pre className="max-h-64 overflow-auto rounded-xl border border-subtle bg-[#0A1120] p-3 font-mono text-[11px] text-emerald-200">
                {JSON.stringify(simResponse, null, 2)}
              </pre>
            ) : null}
          </div>
        ) : null}
      </section>

      {/* Live MCP Streamable HTTP JSON-RPC 2.0 Inspector */}
      <section className="vin-card p-5 space-y-3">
        <div>
          <h2 className="text-base font-bold text-vin-text">
            Интерактивный MCP Live Inspector (Streamable HTTP JSON-RPC 2.0)
          </h2>
          <p className="mt-0.5 text-xs text-vin-muted">
            Прямая проверка протокола Model Context Protocol (<code className="font-mono text-sky-300">initialize</code>, 20 инструментов <code className="font-mono text-sky-300">tools/list</code> и вызовы <code className="font-mono text-sky-300">tools/call</code>).
          </p>
        </div>
        <McpLiveInspector />
      </section>

      {/* PWA Install & Mobile API section */}
      <section className="grid gap-4 md:grid-cols-2">
        <div className="vin-card p-5 space-y-3">
          <div className="flex items-center gap-2 text-base font-bold text-vin-text">
            <Smartphone className="h-5 w-5 text-vin-accent-bright" />
            <span>Установка PWA на смартфон</span>
          </div>
          <div className="rounded-xl bg-[#0A1120] p-3.5 text-xs space-y-1">
            <div className="font-semibold text-sky-300">iOS (iPhone / iPad · Safari)</div>
            <p className="text-vin-muted">
              1. Откройте сайт в Safari → нажмите кнопку «Поделиться» (квадрат со стрелкой вверх).
              2. Выберите <b>«На экран „Домой“»</b> → иконка VIN.AI установится как нативное приложение.
            </p>
          </div>
          <div className="rounded-xl bg-[#0A1120] p-3.5 text-xs space-y-1">
            <div className="font-semibold text-emerald-300">Android (Chrome / Edge)</div>
            <p className="text-vin-muted">
              1. Откройте сайт в Chrome → нажмите меню ⋮ или баннер внизу экрана.
              2. Выберите <b>«Установить приложение»</b> — поддержка Service Worker и офлайн-кэша активна.
            </p>
          </div>
        </div>

        <div className="vin-card p-5 space-y-3">
          <div className="text-base font-bold text-vin-text">
            Нативное мобильное API (Android & iOS · <code className="font-mono text-sky-300">mobile_ready/</code>)
          </div>
          <ul className="space-y-2 text-xs text-vin-muted">
            <li>• Версионированный REST API: <code className="font-mono text-vin-text">/api/v1/*</code> + OpenAPI Swagger (<code className="font-mono text-sky-300">/docs</code>)</li>
            <li>• JWT Bearer авторизация: <code className="font-mono text-vin-text">POST /api/v1/auth/token</code></li>
            <li>• Deep link возврата из банков после оплаты СБП: <code className="font-mono text-emerald-300">vinai://payment/callback</code></li>
            <li>• Push-уведомления FCM (Android) и APNs (iOS): <code className="font-mono text-vin-text">POST /api/v1/auth/push/register</code></li>
          </ul>
        </div>
      </section>
    </div>
  );
}

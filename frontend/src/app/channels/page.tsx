"use client";

import React, { useEffect, useState } from "react";
import {
  Bot,
  Brain,
  CheckCircle2,
  Cpu,
  ExternalLink,
  Loader2,
  MessageSquare,
  Power,
  Send,
  ShieldCheck,
  Smartphone,
  Sparkles,
} from "lucide-react";
import { McpLiveInspector } from "@/components/McpLiveInspector";
import { QrMatrix } from "@/components/QrMatrix";

const BOTS = [
  {
    id: "max" as const,
    name: "MAX Мессенджер",
    handle: "@se14862059_1_bot",
    url: "https://max.ru/se14862059_1_bot",
    desc: "Живой бот @se14862059_1_bot: фото СТС, OBD-II диагностика, шпаргалка ТО, ссылка клиенту СТО (+20%) и пуши об оплате СБП.",
    badge: "Живой бот 24/7 (MAX API)",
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

  // Live Control Center state
  const [maxStatus, setMaxStatus] = useState<{
    configured: boolean;
    running: boolean;
    api_base_url: string;
    bot_info?: { name?: string; username?: string; url?: string } | null;
    messages_processed: number;
    last_error?: string | null;
  } | null>(null);
  const [maxTokenInput, setMaxTokenInput] = useState("");
  const [maxBusy, setMaxBusy] = useState(false);
  const [maxMsg, setMaxMsg] = useState<string | null>(null);

  const [llmInfo, setLlmInfo] = useState<{
    active_provider: string;
    configured: boolean;
    model: string;
    rf_152fz_compliant: boolean;
    available_providers?: Record<string, boolean>;
  } | null>(null);
  const [llmPingRes, setLlmPingRes] = useState<{
    ok: boolean;
    used_live_llm: boolean;
    provider: string;
    model: string;
    latency_ms: number;
    reply: string;
    vision_model?: string;
  } | null>(null);
  const [llmBusy, setLlmBusy] = useState(false);
  const [showLlmConfig, setShowLlmConfig] = useState(false);
  const [llmProvDraft, setLlmProvDraft] = useState("gigachat");
  const [llmModelDraft, setLlmModelDraft] = useState("");
  const [llmKeyDraft, setLlmKeyDraft] = useState("");
  const [llmBaseUrlDraft, setLlmBaseUrlDraft] = useState("");

  const [ykTestRes, setYkTestRes] = useState<{
    connected: boolean;
    url?: string;
    tools_count: number;
    latency_ms: number;
    error?: string | null;
    tools?: Array<{ name: string }>;
  } | null>(null);
  const [ykBusy, setYkBusy] = useState(false);

  async function refreshControlCenter() {
    const [mRes, lRes] = await Promise.all([
      fetch("/api/v1/channels/max/status").catch(() => null),
      fetch("/api/v1/integrations/llm-status").catch(() => null),
    ]);
    if (mRes && mRes.ok) {
      setMaxStatus(await mRes.json());
    }
    if (lRes && lRes.ok) {
      const ld = await lRes.json();
      setLlmInfo(ld);
      setLlmProvDraft(ld.active_provider || "gigachat");
    }
  }

  useEffect(() => {
    void refreshControlCenter();
  }, []);

  async function handleConnectMax() {
    if (!maxTokenInput.trim()) return;
    setMaxBusy(true);
    setMaxMsg(null);
    try {
      const res = await fetch("/api/v1/channels/max/connect", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ bot_token: maxTokenInput.trim(), persist_env: true }),
      });
      if (res.ok) {
        const data = await res.json();
        if (data.status) setMaxStatus(data.status);
        if (data.ok) {
          setMaxTokenInput("");
          const uname = data.status?.bot_info?.username;
          setMaxMsg(`Бот MAX запущен в реальном времени${uname ? ` (@${uname})` : ""}!`);
        } else {
          setMaxMsg(data.error || "Не удалось проверить токен MAX.");
        }
      }
    } finally {
      setMaxBusy(false);
    }
  }

  async function handleDisconnectMax() {
    setMaxBusy(true);
    try {
      const res = await fetch("/api/v1/channels/max/disconnect", { method: "POST" });
      if (res.ok) {
        const data = await res.json();
        if (data.status) setMaxStatus(data.status);
        setMaxMsg("Поллинг MAX остановлен.");
      }
    } finally {
      setMaxBusy(false);
    }
  }

  async function handleTestLiveLlm() {
    setLlmBusy(true);
    try {
      const res = await fetch("/api/v1/integrations/llm/test", { method: "POST" });
      if (res.ok) {
        setLlmPingRes(await res.json());
      }
    } finally {
      setLlmBusy(false);
    }
  }

  async function handleSaveLlmConfig() {
    setLlmBusy(true);
    try {
      const res = await fetch("/api/v1/integrations/llm/config", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          provider: llmProvDraft,
          model: llmModelDraft.trim() || undefined,
          api_key: llmKeyDraft.trim() || undefined,
          base_url: llmBaseUrlDraft.trim() || undefined,
          persist_env: true,
        }),
      });
      if (res.ok) {
        const data = await res.json();
        setLlmInfo(data.llm);
        setLlmKeyDraft("");
        setShowLlmConfig(false);
        await handleTestLiveLlm();
      }
    } finally {
      setLlmBusy(false);
    }
  }

  async function handleTestYooKassaMcp() {
    setYkBusy(true);
    try {
      const res = await fetch("/api/v1/integrations/yookassa-mcp/test", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      if (res.ok) {
        setYkTestRes(await res.json());
      }
    } finally {
      setYkBusy(false);
    }
  }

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

      {/* Live Final Pitch Control Center: MAX Bot + Neural Networks + YooKassa MCP */}
      <section className="vin-card-elevated p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-bold text-vin-text sm:text-lg">
              Пульт готовности к финальной защите (Live Control Center)
            </h2>
            <p className="text-xs text-vin-muted">
              Подключение живого бота MAX (без белого IP/домена), проверка нейросетей (GigaChat + Vision + резерв) и тест <code className="font-mono text-sky-300">https://mcp.yookassa.ru</code>.
            </p>
          </div>
          <button
            type="button"
            onClick={() => void refreshControlCenter()}
            className="rounded-xl border border-subtle bg-[#0A1120] px-3 py-1.5 text-xs font-semibold text-sky-300 hover:border-sky-400"
          >
            Обновить статусы
          </button>
        </div>

        <div className="grid gap-4 lg:grid-cols-3">
          {/* 1. MAX Bot Live Poller */}
          <div className="rounded-xl border border-subtle bg-[#0A1120]/85 p-4 text-xs space-y-3">
            <div className="flex items-center justify-between gap-2">
              <span className="flex items-center gap-1.5 font-bold text-vin-text">
                <Bot className="h-4 w-4 text-sky-400" /> Живой бот MAX
              </span>
              <span
                className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                  maxStatus?.running
                    ? "bg-emerald-500/20 text-emerald-300"
                    : "bg-amber-500/20 text-amber-200"
                }`}
              >
                {maxStatus?.running ? "Онлайн (Long-Polling)" : "Ожидает токен"}
              </span>
            </div>

            {maxStatus?.bot_info?.username ? (
              <div className="rounded-lg border border-emerald-500/35 bg-emerald-500/10 p-2.5 text-[11px] text-emerald-200">
                <div>
                  Бот: <b>{maxStatus.bot_info.name}</b> (@{maxStatus.bot_info.username})
                </div>
                <div>
                  Обработано событий: <b>{maxStatus.messages_processed}</b> · {maxStatus.api_base_url}
                </div>
              </div>
            ) : (
              <div className="rounded-lg bg-[#111C33] p-2.5 text-[11px] text-vin-muted space-y-1">
                <div>1. В MAX откройте <b>@MasterBot</b> → <code className="text-sky-300">/create</code> или зайдите на <code className="text-sky-300">dev.max.ru</code>.</div>
                <div>2. Скопируйте «Токен доступа» и вставьте ниже — бот сразу начнёт отвечать на фото СТС, VIN и создавать оплаты ЮKassa!</div>
              </div>
            )}

            <div className="flex gap-1.5">
              <input
                type="password"
                value={maxTokenInput}
                onChange={(e) => setMaxTokenInput(e.target.value)}
                placeholder="Вставьте MAX_BOT_TOKEN..."
                className="flex-1 min-w-0 rounded-lg border border-subtle bg-[#111C33] px-2.5 py-1.5 font-mono text-[11px] text-vin-text"
              />
              <button
                type="button"
                disabled={maxBusy || !maxTokenInput.trim()}
                onClick={() => void handleConnectMax()}
                className="shrink-0 rounded-lg bg-vin-accent px-3 py-1.5 text-[11px] font-bold text-slate-950 hover:bg-vin-accent-bright disabled:opacity-50"
              >
                {maxBusy ? "..." : "Запустить"}
              </button>
              {maxStatus?.running ? (
                <button
                  type="button"
                  disabled={maxBusy}
                  onClick={() => void handleDisconnectMax()}
                  className="shrink-0 rounded-lg border border-red-400/40 bg-red-500/15 px-2 py-1.5 text-red-200"
                  title="Остановить поллинг MAX"
                >
                  <Power className="h-3.5 w-3.5" />
                </button>
              ) : null}
            </div>

            {maxMsg || maxStatus?.last_error ? (
              <div className="text-[11px] text-sky-300">{maxMsg || maxStatus?.last_error}</div>
            ) : null}
          </div>

          {/* 2. Neural Networks Cascade */}
          <div className="rounded-xl border border-subtle bg-[#0A1120]/85 p-4 text-xs space-y-3">
            <div className="flex items-center justify-between gap-2">
              <span className="flex items-center gap-1.5 font-bold text-vin-text">
                <Brain className="h-4 w-4 text-emerald-400" /> Нейросети и Vision OCR
              </span>
              <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-[10px] font-bold text-emerald-300">
                {llmInfo ? `${llmInfo.active_provider} · ${llmInfo.model}` : "GigaChat"}
              </span>
            </div>

            <div className="rounded-lg bg-[#111C33] p-2.5 text-[11px] text-vin-muted space-y-1">
              <div>• Оркестрация и ответы: <b className="text-vin-text">{llmInfo?.active_provider || "gigachat"}</b> (каскад настроенных LLM → fallback)</div>
              <div>• Распознавание фото СТС/детали: <b className="text-sky-300">GigaChat-Pro Vision → Yandex OCR</b></div>
            </div>

            <div className="flex flex-wrap gap-1.5">
              <button
                type="button"
                disabled={llmBusy}
                onClick={() => void handleTestLiveLlm()}
                className="flex-1 inline-flex items-center justify-center gap-1.5 rounded-lg bg-emerald-400 px-3 py-1.5 text-[11px] font-bold text-slate-950 hover:bg-emerald-300 disabled:opacity-60"
              >
                {llmBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
                <span>Тест живого ответа</span>
              </button>
              <button
                type="button"
                onClick={() => setShowLlmConfig((v) => !v)}
                className="rounded-lg border border-subtle bg-[#162442] px-2.5 py-1.5 text-[11px] font-semibold text-sky-200"
              >
                {showLlmConfig ? "Скрыть" : "Сменить ИИ"}
              </button>
            </div>

            {showLlmConfig ? (
              <div className="space-y-1.5 rounded-lg border border-sky-400/30 bg-[#111C33] p-2.5">
                <select
                  value={llmProvDraft}
                  onChange={(e) => setLlmProvDraft(e.target.value)}
                  className="w-full rounded border border-subtle bg-[#0A1120] px-2 py-1 text-[11px] text-vin-text"
                >
                  <option value="gigachat">Sber GigaChat (152-ФЗ РФ)</option>
                  <option value="openai">OpenAI / OpenRouter / DeepSeek</option>
                  <option value="cloudru_qwen">Cloud.ru / Qwen</option>
                  <option value="gemini">Google Gemini</option>
                  <option value="yandexgpt">YandexGPT</option>
                  <option value="deterministic">Только локальный MCP-движок</option>
                </select>
                <input
                  value={llmModelDraft}
                  onChange={(e) => setLlmModelDraft(e.target.value)}
                  placeholder="Модель (опционально, напр. GigaChat-Pro / gpt-4o-mini)"
                  className="w-full rounded border border-subtle bg-[#0A1120] px-2 py-1 text-[11px] text-vin-text"
                />
                <input
                  type="password"
                  value={llmKeyDraft}
                  onChange={(e) => setLlmKeyDraft(e.target.value)}
                  placeholder="API Key / Auth Key (если нужно обновить)"
                  className="w-full rounded border border-subtle bg-[#0A1120] px-2 py-1 font-mono text-[11px] text-vin-text"
                />
                <input
                  value={llmBaseUrlDraft}
                  onChange={(e) => setLlmBaseUrlDraft(e.target.value)}
                  placeholder="Base URL (для OpenRouter/DeepSeek, опционально)"
                  className="w-full rounded border border-subtle bg-[#0A1120] px-2 py-1 font-mono text-[11px] text-vin-text"
                />
                <button
                  type="button"
                  disabled={llmBusy}
                  onClick={() => void handleSaveLlmConfig()}
                  className="w-full rounded-lg bg-vin-accent py-1.5 text-[11px] font-bold text-slate-950"
                >
                  Применить и проверить ИИ
                </button>
              </div>
            ) : null}

            {llmPingRes ? (
              <div
                className={`rounded-lg border p-2 text-[11px] ${
                  llmPingRes.used_live_llm
                    ? "border-emerald-500/35 bg-emerald-500/10 text-emerald-200"
                    : "border-amber-500/35 bg-amber-500/10 text-amber-200"
                }`}
              >
                <div className="font-semibold">
                  {llmPingRes.provider} ({llmPingRes.model}) · {llmPingRes.latency_ms} мс
                </div>
                <div className="mt-0.5 line-clamp-2">{llmPingRes.reply}</div>
              </div>
            ) : null}
          </div>

          {/* 3. Live YooKassa Official MCP */}
          <div className="rounded-xl border border-subtle bg-[#0A1120]/85 p-4 text-xs space-y-3">
            <div className="flex items-center justify-between gap-2">
              <span className="flex items-center gap-1.5 font-bold text-vin-text">
                <ShieldCheck className="h-4 w-4 text-sky-400" /> Официальный ЮKassa MCP
              </span>
              <span className="rounded-full bg-sky-500/20 px-2 py-0.5 text-[10px] font-bold text-sky-300">
                mcp.yookassa.ru
              </span>
            </div>

            <div className="rounded-lg bg-[#111C33] p-2.5 text-[11px] text-vin-muted space-y-1">
              <div>• Магазин ЮKassa: <b className="font-mono text-vin-text">1550242</b> (Streamable HTTP)</div>
              <div>• При оплате по СБП / счёту автоматически создаются живые ссылки <code className="text-sky-300">https://yookassa.ru/my/i/...</code></div>
            </div>

            <button
              type="button"
              disabled={ykBusy}
              onClick={() => void handleTestYooKassaMcp()}
              className="flex w-full items-center justify-center gap-1.5 rounded-lg border border-sky-400/45 bg-sky-500/15 py-1.5 text-[11px] font-bold text-sky-200 hover:bg-vin-accent hover:text-slate-950 disabled:opacity-60"
            >
              {ykBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Cpu className="h-3.5 w-3.5" />}
              <span>Проверить 7 инструментов ЮKassa MCP</span>
            </button>

            {ykTestRes ? (
              <div
                className={`rounded-lg border p-2 text-[11px] ${
                  ykTestRes.connected
                    ? "border-emerald-500/35 bg-emerald-500/10 text-emerald-200"
                    : "border-amber-500/35 bg-amber-500/10 text-amber-200"
                }`}
              >
                {ykTestRes.connected ? (
                  <>
                    <div className="flex items-center gap-1 font-semibold">
                      <CheckCircle2 className="h-3.5 w-3.5" /> Подключено: {ykTestRes.tools_count} инструментов · {ykTestRes.latency_ms} мс
                    </div>
                    {ykTestRes.tools ? (
                      <div className="mt-0.5 font-mono text-[10px] text-sky-200">
                        {ykTestRes.tools.map((t) => t.name).join(", ")}
                      </div>
                    ) : null}
                  </>
                ) : (
                  <div>{ykTestRes.error || "Локальный MCP-симулятор активен"}</div>
                )}
              </div>
            ) : null}
          </div>
        </div>
      </section>

      {/* Messenger Bot Cards with QR */}
      <section className="grid gap-4 lg:grid-cols-3">
        {BOTS.map((bot) => {
          const liveMaxUrl =
            bot.id === "max" && maxStatus?.bot_info?.url ? maxStatus.bot_info.url : bot.url;
          const liveMaxHandle =
            bot.id === "max" && maxStatus?.bot_info?.username
              ? `@${maxStatus.bot_info.username}`
              : bot.handle;
          return (
          <div key={bot.id} className="vin-card flex flex-col justify-between p-5">
            <div>
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 text-base font-bold text-vin-text">
                  <Bot className="h-4 w-4 text-vin-accent-bright" />
                  {bot.name}
                </span>
                <span className="rounded-full bg-sky-500/15 px-2 py-0.5 text-[10px] font-semibold text-sky-300">
                  {bot.id === "max" && maxStatus?.running ? "Live Online ✓" : bot.badge}
                </span>
              </div>
              <p className="mt-2 text-xs leading-relaxed text-vin-muted">{bot.desc}</p>
              <div className="mt-4 flex justify-center">
                <QrMatrix seed={liveMaxUrl} size={120} label={liveMaxHandle} />
              </div>
            </div>
            <a
              href={liveMaxUrl}
              target="_blank"
              rel="noreferrer"
              className="mt-4 flex items-center justify-center gap-1.5 rounded-xl border border-sky-400/35 bg-sky-500/10 py-2.5 text-xs font-semibold text-sky-300 transition hover:bg-vin-accent hover:text-slate-950"
            >
              <span>Открыть {liveMaxHandle}</span>
              <ExternalLink className="h-3.5 w-3.5" />
            </a>
          </div>
          );
        })}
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
            Прямая проверка протокола Model Context Protocol (<code className="font-mono text-sky-300">initialize</code>, 23 инструмента <code className="font-mono text-sky-300">tools/list</code> и вызовы <code className="font-mono text-sky-300">tools/call</code>).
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

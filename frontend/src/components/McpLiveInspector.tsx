"use client";

import React, { useState } from "react";
import { Activity, Loader2, Play, Terminal } from "lucide-react";

interface RpcPreset {
  id: string;
  label: string;
  payload: Record<string, unknown>;
}

const RPC_PRESETS: RpcPreset[] = [
  {
    id: "initialize",
    label: "initialize (Handshake)",
    payload: {
      jsonrpc: "2.0",
      id: 1,
      method: "initialize",
      params: { protocolVersion: "2024-11-05", clientInfo: { name: "hackathon-inspector", version: "1.0" } },
    },
  },
  {
    id: "tools_list",
    label: "tools/list (23 tools)",
    payload: {
      jsonrpc: "2.0",
      id: 2,
      method: "tools/list",
      params: {},
    },
  },
  {
    id: "yk_create_payment",
    label: "ЮKassa: create_yookassa_payment",
    payload: {
      jsonrpc: "2.0",
      id: 3,
      method: "tools/call",
      params: {
        name: "create_yookassa_payment",
        arguments: {
          order_id: "ORD-MCP-DEMO",
          amount_rub: 4950,
          payment_method: "sbp",
          two_stage: false,
          idempotence_key: "mcp-inspector-demo-01",
          description: "VIN.AI ТО Kia Rio IV (MCP Inspector)",
        },
      },
    },
  },
  {
    id: "yk_create_invoice",
    label: "ЮKassa: create_yookassa_invoice",
    payload: {
      jsonrpc: "2.0",
      id: 4,
      method: "tools/call",
      params: {
        name: "create_yookassa_invoice",
        arguments: {
          order_id: "ORD-INV-MCP",
          amount_rub: 18400,
          description: "Счёт СТО на диски BMW X5 G05",
          expires_in_hours: 48,
        },
      },
    },
  },
  {
    id: "yk_list_payments",
    label: "ЮKassa: list_yookassa_payments",
    payload: {
      jsonrpc: "2.0",
      id: 5,
      method: "tools/call",
      params: {
        name: "list_yookassa_payments",
        arguments: { days: 30, limit: 10 },
      },
    },
  },
  {
    id: "yk_list_refunds",
    label: "ЮKassa: list_yookassa_refunds",
    payload: {
      jsonrpc: "2.0",
      id: 6,
      method: "tools/call",
      params: {
        name: "list_yookassa_refunds",
        arguments: { days: 30, limit: 10 },
      },
    },
  },
  {
    id: "decode_vin",
    label: "call: decode_vin_or_sts",
    payload: {
      jsonrpc: "2.0",
      id: 7,
      method: "tools/call",
      params: {
        name: "decode_vin_or_sts",
        arguments: { vin_or_frame: "Z94K241BAKR148920", vehicle_type: "passenger" },
      },
    },
  },
];

export function McpLiveInspector() {
  const [selectedId, setSelectedId] = useState<string>("initialize");
  const [payloadText, setPayloadText] = useState<string>(() =>
    JSON.stringify(RPC_PRESETS[0].payload, null, 2)
  );
  const [loading, setLoading] = useState(false);
  const [latencyMs, setLatencyMs] = useState<number | null>(null);
  const [statusCode, setStatusCode] = useState<number | null>(null);
  const [responseBody, setResponseBody] = useState<Record<string, unknown> | null>(null);

  function selectPreset(preset: RpcPreset) {
    setSelectedId(preset.id);
    setPayloadText(JSON.stringify(preset.payload, null, 2));
    void executeRpcPayload(preset.payload);
  }

  async function executeRpcPayload(customObj?: Record<string, unknown>) {
    let parsed: Record<string, unknown>;
    if (customObj) {
      parsed = customObj;
    } else {
      try {
        parsed = JSON.parse(payloadText);
      } catch (err) {
        setResponseBody({
          error: "Невалидный JSON в редакторе запроса",
          detail: err instanceof Error ? err.message : String(err),
        });
        return;
      }
    }
    setLoading(true);
    const t0 = performance.now();
    try {
      const res = await fetch("/api/v1/mcp/rpc", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(parsed),
      });
      setStatusCode(res.status);
      setLatencyMs(Math.round(performance.now() - t0));
      setResponseBody(await res.json());
    } catch (err) {
      setLatencyMs(Math.round(performance.now() - t0));
      setResponseBody({ error: err instanceof Error ? err.message : "RPC network error" });
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-3 rounded-xl border border-sky-400/30 bg-[#0A1120]/90 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Terminal className="h-4 w-4 text-vin-accent-bright" />
          <span className="text-xs font-bold uppercase tracking-wider text-sky-300">
            MCP Live Inspector · POST /api/v1/mcp/rpc (JSON-RPC 2.0)
          </span>
        </div>
        {statusCode !== null ? (
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-300">
            <Activity className="h-3 w-3" /> HTTP {statusCode} · {latencyMs ?? 0} ms
          </span>
        ) : null}
      </div>

      <div className="flex flex-wrap gap-1.5">
        {RPC_PRESETS.map((preset) => (
          <button
            key={preset.id}
            type="button"
            disabled={loading}
            onClick={() => selectPreset(preset)}
            className={`rounded-lg border px-2.5 py-1.5 font-mono text-[11px] transition ${
              selectedId === preset.id
                ? "border-sky-400 bg-sky-500/20 text-sky-200 font-semibold"
                : "border-subtle bg-[#111C33] text-vin-muted hover:text-vin-text"
            }`}
          >
            {preset.label}
          </button>
        ))}
        <button
          type="button"
          disabled={loading}
          onClick={() => void executeRpcPayload()}
          className="ml-auto inline-flex items-center gap-1.5 rounded-lg bg-vin-accent px-3 py-1.5 text-xs font-bold text-slate-950 transition hover:bg-vin-accent-bright disabled:opacity-60"
        >
          {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
          <span>Выполнить RPC</span>
        </button>
      </div>

      <div className="grid gap-3 md:grid-cols-2">
        <div>
          <div className="mb-1 text-[11px] font-semibold text-vin-muted">
            Запрос JSON-RPC 2.0 → /api/v1/mcp/rpc (редактируемый)
          </div>
          <textarea
            rows={10}
            value={payloadText}
            onChange={(e) => setPayloadText(e.target.value)}
            className="h-56 w-full rounded-lg border border-subtle bg-[#111C33] p-2.5 font-mono text-[11px] text-sky-200 focus:border-sky-400 focus:outline-none"
          />
        </div>
        <div>
          <div className="mb-1 text-[11px] font-semibold text-vin-muted">
            Живой ответ шлюза MCP
          </div>
          <pre className="h-56 overflow-auto rounded-lg border border-subtle bg-[#111C33] p-2.5 font-mono text-[11px] text-emerald-200">
            {responseBody
              ? JSON.stringify(responseBody, null, 2)
              : "// Нажмите любой пресет или «Выполнить RPC», чтобы проверить настоящий Streamable HTTP MCP-шлюз"}
          </pre>
        </div>
      </div>
    </div>
  );
}

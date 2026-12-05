"use client";

import React, { useState } from "react";
import { ChevronDown, ChevronUp, Cpu, Sparkles, Terminal } from "lucide-react";
import type { MCPTraceStep } from "@/lib/types";
import { McpLiveInspector } from "./McpLiveInspector";

interface McpTracePanelProps {
  trace: MCPTraceStep[];
}

export function McpTracePanel({ trace }: McpTracePanelProps) {
  const [expandedStep, setExpandedStep] = useState<number | null>(null);
  const [showInspector, setShowInspector] = useState(false);

  return (
    <section className="vin-card p-4 sm:p-5">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Terminal className="h-4 w-4 text-vin-accent-bright" />
          <h2 className="text-sm font-bold uppercase tracking-wider text-vin-text">
            Ход работы AI-агента (MCP Trace)
          </h2>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setShowInspector((prev) => !prev)}
            className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold transition ${
              showInspector
                ? "border-sky-400 bg-vin-accent text-slate-950"
                : "border-sky-400/40 bg-sky-500/15 text-sky-300 hover:bg-sky-500/25"
            }`}
          >
            {showInspector ? "Скрыть Live Inspector" : "Проверить MCP-шлюз (JSON-RPC)"}
          </button>
          <span className="rounded-full border border-sky-400/30 bg-sky-500/10 px-2.5 py-0.5 text-[11px] font-medium text-sky-300">
            {trace.length > 0 ? `${trace.length} MCP-вызовов` : "Ожидает запроса"}
          </span>
        </div>
      </div>

      {showInspector ? (
        <div className="mb-4">
          <McpLiveInspector />
        </div>
      ) : null}

      {trace.length === 0 ? (
        <div className="rounded-xl border border-dashed border-subtle bg-[#0A1120]/60 p-4 text-xs text-vin-muted">
          Запустите любой демо-сценарий или отправьте запрос (VIN, фото СТС, голос) — здесь в реальном времени отобразятся вызовы MCP-инструментов, аргументы, ответы и автономные решения агента.
        </div>
      ) : (
        <div className="space-y-2.5">
          {trace.map((step) => {
            const isOpen = expandedStep === step.step;
            return (
              <div
                key={step.step}
                className="rounded-xl border border-subtle bg-[#0A1120]/80 p-3 transition hover:border-sky-400/35"
              >
                <button
                  type="button"
                  onClick={() => setExpandedStep(isOpen ? null : step.step)}
                  className="flex w-full items-start justify-between gap-2 text-left"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="inline-flex h-5 w-5 items-center justify-center rounded-md bg-sky-500/20 text-[11px] font-bold text-sky-300">
                        {step.step}
                      </span>
                      <code className="font-mono text-xs font-semibold text-vin-accent-bright">
                        {step.tool_name}
                      </code>
                      <span className="rounded bg-[#162442] px-1.5 py-0.5 text-[10px] text-vin-muted">
                        {step.server_name}
                      </span>
                      <span className="rounded bg-emerald-500/10 px-1.5 py-0.5 text-[10px] text-emerald-300">
                        {step.transport} · {step.latency_ms} ms
                      </span>
                    </div>
                    <p className="text-xs text-vin-text">{step.result_summary}</p>
                    {step.autonomous_decision ? (
                      <div className="inline-flex items-center gap-1 text-[11px] text-sky-300">
                        <Sparkles className="h-3 w-3 shrink-0" />
                        <span>{step.autonomous_decision}</span>
                      </div>
                    ) : null}
                  </div>
                  {isOpen ? (
                    <ChevronUp className="h-4 w-4 shrink-0 text-vin-muted" />
                  ) : (
                    <ChevronDown className="h-4 w-4 shrink-0 text-vin-muted" />
                  )}
                </button>

                {isOpen ? (
                  <div className="mt-3 grid gap-2 border-t border-subtle pt-3 text-[11px] sm:grid-cols-2">
                    <div>
                      <div className="mb-1 flex items-center gap-1 font-semibold text-vin-muted">
                        <Cpu className="h-3 w-3" /> Аргументы JSON-RPC
                      </div>
                      <pre className="max-h-40 overflow-auto rounded-lg bg-[#111C33] p-2 font-mono text-[10px] text-slate-300">
                        {JSON.stringify(step.arguments, null, 2)}
                      </pre>
                    </div>
                    <div>
                      <div className="mb-1 font-semibold text-vin-muted">
                        Ответ MCP-сервера
                      </div>
                      <pre className="max-h-40 overflow-auto rounded-lg bg-[#111C33] p-2 font-mono text-[10px] text-emerald-200">
                        {JSON.stringify(step.result, null, 2)}
                      </pre>
                    </div>
                  </div>
                ) : null}
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}

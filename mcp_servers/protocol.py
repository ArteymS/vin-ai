"""JSON-RPC 2.0 Model Context Protocol (MCP) server & multi-transport client bridge.

Supports:
- Standard MCP JSON-RPC 2.0 methods: initialize, notifications/initialized, ping, tools/list, tools/call
- Transports: stdio (subprocess), Streamable HTTP / SSE (httpx), and deterministic local fallback
- Python 3.9+ compatibility
"""

from __future__ import annotations

import asyncio
import json
import shlex
import sys
import time
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple

import httpx


MCPHandler = Callable[[Dict[str, Any]], Awaitable[Dict[str, Any]]]


@dataclass
class MCPToolDefinition:
    """Declarative definition of an atomic MCP tool."""

    name: str
    description: str
    input_schema: Dict[str, Any]
    handler: MCPHandler

    def to_mcp_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.input_schema,
        }


class MCPServer:
    """Spec-compliant JSON-RPC 2.0 MCP Server with stdio and in-process execution."""

    PROTOCOL_VERSION = "2024-11-05"

    def __init__(self, name: str, version: str = "1.0.0") -> None:
        self.name = name
        self.version = version
        self._tools: Dict[str, MCPToolDefinition] = {}

    def register_tool(self, tool: MCPToolDefinition) -> None:
        self._tools[tool.name] = tool

    def list_tools(self) -> List[Dict[str, Any]]:
        return [tool.to_mcp_dict() for tool in self._tools.values()]

    async def call_tool(self, name: str, arguments: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if name not in self._tools:
            raise KeyError("Unknown MCP tool: %s" % name)
        tool = self._tools[name]
        result = await tool.handler(arguments or {})
        return result

    async def handle_jsonrpc(self, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Process a single JSON-RPC 2.0 request or notification."""
        req_id = payload.get("id")
        method = payload.get("method", "")
        params = payload.get("params") or {}

        if method == "notifications/initialized":
            return None

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": self.PROTOCOL_VERSION,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": self.name, "version": self.version},
                },
            }

        if method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}

        if method == "tools/list":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"tools": self.list_tools()},
            }

        if method == "tools/call":
            tool_name = params.get("name")
            arguments = params.get("arguments") or {}
            if not tool_name or tool_name not in self._tools:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {
                        "code": -32601,
                        "message": "Tool not found: %s" % tool_name,
                    },
                }
            try:
                structured = await self.call_tool(tool_name, arguments)
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": json.dumps(structured, ensure_ascii=False),
                            }
                        ],
                        "structuredContent": structured,
                        "isError": False,
                    },
                }
            except Exception as exc:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": str(exc)}],
                        "isError": True,
                    },
                }

        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": "Method not found: %s" % method},
        }

    async def run_stdio(self) -> None:
        """Run as a standalone MCP stdio server reading newline-delimited JSON-RPC."""
        loop = asyncio.get_running_loop()
        while True:
            line = await loop.run_in_executor(None, sys.stdin.readline)
            if not line:
                break
            raw = line.strip()
            if not raw:
                continue
            try:
                msg = json.loads(raw)
                response = await self.handle_jsonrpc(msg)
            except Exception as exc:
                response = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": "Parse error: %s" % exc},
                }
            if response is not None:
                sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
                sys.stdout.flush()


@dataclass
class MCPCallRecord:
    """Telemetry record for UI MCP Trace."""

    server_name: str
    tool_name: str
    transport: str
    latency_ms: int
    arguments: Dict[str, Any]
    result: Dict[str, Any]
    fallback_used: bool = False
    error: Optional[str] = None
    notes: List[str] = field(default_factory=list)


RemoteMapper = Callable[
    [str, Dict[str, Any], List[Dict[str, Any]]],
    Optional[Tuple[str, Dict[str, Any]]],
]
RemoteNormalizer = Callable[
    [str, Dict[str, Any], Dict[str, Any]],
    Dict[str, Any],
]
RemoteFallbackMapper = Callable[
    [str, Dict[str, Any], List[Dict[str, Any]], str],
    Optional[Tuple[str, Dict[str, Any]]],
]


class RemoteMCPToolError(RuntimeError):
    """Application-level MCP tool error or local-only skip that preserves the HTTP session."""


class MCPClientBridge:
    """Connects to an external MCP server (Streamable HTTP / SSE / stdio) with local fallback."""

    def __init__(
        self,
        server_name: str,
        local_server: MCPServer,
        transport_mode: str = "auto",
        external_url: str = "",
        external_command: str = "",
        bearer_token: str = "",
        timeout_seconds: float = 8.0,
        remote_mapper: Optional[RemoteMapper] = None,
        remote_normalizer: Optional[RemoteNormalizer] = None,
        remote_fallback_mapper: Optional[RemoteFallbackMapper] = None,
    ) -> None:
        self.server_name = server_name
        self.local_server = local_server
        self.transport_mode = (transport_mode or "auto").lower()
        self.external_url = (external_url or "").strip()
        self.external_command = (external_command or "").strip()
        self.bearer_token = (bearer_token or "").strip()
        self.timeout_seconds = timeout_seconds
        self.remote_mapper = remote_mapper
        self.remote_normalizer = remote_normalizer
        self.remote_fallback_mapper = remote_fallback_mapper
        self._http_session_id: Optional[str] = None
        self._http_initialized: bool = False
        self._remote_tools: Optional[List[Dict[str, Any]]] = None

    def update_connection(
        self,
        external_url: str = "",
        bearer_token: str = "",
        transport_mode: str = "auto",
    ) -> None:
        self.external_url = (external_url or "").strip()
        self.bearer_token = (bearer_token or "").strip()
        if transport_mode:
            self.transport_mode = transport_mode.strip().lower()
        self._http_session_id = None
        self._http_initialized = False
        self._remote_tools = None

    def _build_http_headers(self, token_override: Optional[str] = None, session_id: Optional[str] = None) -> Dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        tok = self.bearer_token if token_override is None else token_override.strip()
        if tok:
            headers["Authorization"] = "Bearer %s" % tok
        sid = self._http_session_id if session_id is None else session_id
        if sid:
            headers["Mcp-Session-Id"] = sid
        return headers

    async def _post_http_rpc(
        self,
        client: httpx.AsyncClient,
        url: str,
        payload: Dict[str, Any],
        token_override: Optional[str] = None,
        session_id: Optional[str] = None,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        headers = self._build_http_headers(token_override=token_override, session_id=session_id)
        resp = await client.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        new_sid = resp.headers.get("mcp-session-id") or resp.headers.get("Mcp-Session-Id")
        if resp.status_code == 202 or not resp.text.strip():
            return None, new_sid
        content_type = resp.headers.get("content-type", "")
        if "text/event-stream" in content_type:
            parsed = self._parse_sse_jsonrpc(resp.text, expected_id=payload.get("id"))
        else:
            parsed = resp.json()
        return parsed, new_sid

    async def _ensure_http_session(self, client: httpx.AsyncClient) -> None:
        if self._http_initialized and self._remote_tools is not None:
            return
        init_payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": MCPServer.PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "vinai-orchestrator", "version": "1.1.0"},
            },
        }
        _, sid = await self._post_http_rpc(client, self.external_url, init_payload, session_id="")
        if sid:
            self._http_session_id = sid
        try:
            await self._post_http_rpc(
                client,
                self.external_url,
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
            )
        except Exception:
            pass
        list_resp, sid2 = await self._post_http_rpc(
            client,
            self.external_url,
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        )
        if sid2 and not self._http_session_id:
            self._http_session_id = sid2
        tools = ((list_resp or {}).get("result") or {}).get("tools") or []
        self._remote_tools = tools
        self._http_initialized = True

    async def discover_remote_tools(
        self, override_url: str = "", override_token: str = ""
    ) -> Dict[str, Any]:
        started = time.perf_counter()
        target_url = (override_url or self.external_url).strip()
        target_token = (override_token or self.bearer_token).strip()
        if not target_url:
            return {
                "connected": False,
                "url": "",
                "tools": [],
                "tools_count": 0,
                "latency_ms": 0,
                "error": "URL внешнего MCP-сервера не задан",
            }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds, trust_env=False) as client:
                init_payload = {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": MCPServer.PROTOCOL_VERSION,
                        "capabilities": {},
                        "clientInfo": {"name": "vinai-inspector", "version": "1.1.0"},
                    },
                }
                init_resp, sid = await self._post_http_rpc(
                    client, target_url, init_payload, token_override=target_token, session_id=""
                )
                try:
                    await self._post_http_rpc(
                        client,
                        target_url,
                        {"jsonrpc": "2.0", "method": "notifications/initialized"},
                        token_override=target_token,
                        session_id=sid or "",
                    )
                except Exception:
                    pass
                list_resp, _ = await self._post_http_rpc(
                    client,
                    target_url,
                    {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
                    token_override=target_token,
                    session_id=sid or "",
                )
            tools = ((list_resp or {}).get("result") or {}).get("tools") or []
            if target_url == self.external_url and target_token == self.bearer_token:
                self._remote_tools = tools
                self._http_initialized = True
                if sid:
                    self._http_session_id = sid
            elapsed = max(1, int((time.perf_counter() - started) * 1000))
            return {
                "connected": True,
                "url": target_url,
                "session_id": sid,
                "server_info": ((init_resp or {}).get("result") or {}).get("serverInfo"),
                "tools": tools,
                "tools_count": len(tools),
                "latency_ms": elapsed,
                "error": None,
            }
        except Exception as exc:
            elapsed = max(1, int((time.perf_counter() - started) * 1000))
            return {
                "connected": False,
                "url": target_url,
                "tools": [],
                "tools_count": 0,
                "latency_ms": elapsed,
                "error": str(exc),
            }

    async def call_tool(
        self, tool_name: str, arguments: Dict[str, Any]
    ) -> Tuple[Dict[str, Any], MCPCallRecord]:
        started = time.perf_counter()
        notes: List[str] = []

        # 1. Try Streamable HTTP / SSE if configured (with token or explicit http mode)
        if self.transport_mode in ("auto", "http", "sse") and self.external_url and (
            self.bearer_token or self.transport_mode in ("http", "sse")
        ):
            try:
                data, remote_tool_used = await self._call_http_mcp(tool_name, arguments)
                elapsed = max(1, int((time.perf_counter() - started) * 1000))
                call_notes = ["Remote tool: %s" % remote_tool_used] if remote_tool_used != tool_name else []
                return data, MCPCallRecord(
                    server_name=self.server_name,
                    tool_name=tool_name,
                    transport="streamable-http",
                    latency_ms=elapsed,
                    arguments=arguments,
                    result=data,
                    fallback_used=False,
                    notes=call_notes,
                )
            except RemoteMCPToolError as exc:
                notes.append("Remote MCP skipped/tool error (%s), falling back" % exc)
            except Exception as exc:
                self._http_session_id = None
                self._http_initialized = False
                notes.append("HTTP/SSE MCP unavailable (%s), falling back" % exc)

        # 2. Try external stdio subprocess if configured
        if self.transport_mode in ("auto", "stdio") and self.external_command:
            try:
                data = await self._call_stdio_mcp(tool_name, arguments)
                elapsed = max(1, int((time.perf_counter() - started) * 1000))
                return data, MCPCallRecord(
                    server_name=self.server_name,
                    tool_name=tool_name,
                    transport="stdio",
                    latency_ms=elapsed,
                    arguments=arguments,
                    result=data,
                    fallback_used=False,
                )
            except Exception as exc:
                notes.append("stdio MCP unavailable (%s), falling back" % exc)

        # 3. Local in-process MCP server (JSON-RPC 2.0 validated)
        rpc_req = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": arguments},
        }
        rpc_resp = await self.local_server.handle_jsonrpc(rpc_req)
        elapsed = max(1, int((time.perf_counter() - started) * 1000))
        result_obj = (rpc_resp or {}).get("result") or {}
        if result_obj.get("isError"):
            text_err = ""
            content = result_obj.get("content") or []
            if content:
                text_err = content[0].get("text", "")
            raise RuntimeError(text_err or "MCP tool execution error")

        structured = result_obj.get("structuredContent")
        if structured is None:
            content = result_obj.get("content") or []
            if content and content[0].get("text"):
                structured = json.loads(content[0]["text"])
            else:
                structured = {}

        fallback_used = bool((self.external_url and self.bearer_token) or self.external_command)
        transport_label = "local-mcp-fallback" if fallback_used else "local-mcp"
        return structured, MCPCallRecord(
            server_name=self.server_name,
            tool_name=tool_name,
            transport=transport_label,
            latency_ms=elapsed,
            arguments=arguments,
            result=structured,
            fallback_used=fallback_used,
            notes=notes,
        )

    async def _call_http_mcp(
        self, tool_name: str, arguments: Dict[str, Any]
    ) -> Tuple[Dict[str, Any], str]:
        async with httpx.AsyncClient(timeout=self.timeout_seconds, trust_env=False) as client:
            await self._ensure_http_session(client)
            target_tool = tool_name
            target_args = dict(arguments)
            if self.remote_mapper is not None:
                mapped = self.remote_mapper(tool_name, arguments, self._remote_tools or [])
                if mapped is None:
                    raise RemoteMCPToolError("Tool '%s' is handled by local/API v3 layer" % tool_name)
                target_tool, target_args = mapped

            req_id = int(time.time() * 1000) % 100000
            payload = {
                "jsonrpc": "2.0",
                "id": req_id,
                "method": "tools/call",
                "params": {"name": target_tool, "arguments": target_args},
            }
            try:
                parsed, sid = await self._post_http_rpc(client, self.external_url, payload)
                if sid:
                    self._http_session_id = sid
                if parsed is None:
                    raise RuntimeError("Empty response from remote MCP server")
                structured = self._extract_structured(parsed)
            except RemoteMCPToolError as exc:
                retry = (
                    self.remote_fallback_mapper(
                        tool_name, arguments, self._remote_tools or [], str(exc)
                    )
                    if self.remote_fallback_mapper is not None
                    else None
                )
                if retry is None:
                    raise
                target_tool, target_args = retry
                retry_payload = {
                    "jsonrpc": "2.0",
                    "id": (req_id + 1) % 100000,
                    "method": "tools/call",
                    "params": {"name": target_tool, "arguments": target_args},
                }
                parsed2, sid2 = await self._post_http_rpc(client, self.external_url, retry_payload)
                if sid2:
                    self._http_session_id = sid2
                if parsed2 is None:
                    raise RuntimeError("Empty response from remote MCP server")
                structured = self._extract_structured(parsed2)
        if self.remote_normalizer is not None:
            structured = self.remote_normalizer(tool_name, arguments, structured)
        return structured, target_tool

    async def _call_stdio_mcp(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        cmd_parts = shlex.split(self.external_command)
        proc = await asyncio.create_subprocess_exec(
            *cmd_parts,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        init_msg = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": MCPServer.PROTOCOL_VERSION,
                    "capabilities": {},
                    "clientInfo": {"name": "vinai-orchestrator", "version": "1.0.0"},
                },
            }
        )
        notif_msg = json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"})
        call_msg = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": tool_name, "arguments": arguments},
            }
        )
        stdin_bytes = (init_msg + "\n" + notif_msg + "\n" + call_msg + "\n").encode("utf-8")
        stdout_bytes, stderr_bytes = await asyncio.wait_for(
            proc.communicate(stdin_bytes), timeout=self.timeout_seconds
        )
        if proc.returncode not in (0, None) and not stdout_bytes:
            raise RuntimeError(stderr_bytes.decode("utf-8", errors="ignore"))

        lines = [line.strip() for line in stdout_bytes.decode("utf-8").splitlines() if line.strip()]
        for raw_line in reversed(lines):
            data = json.loads(raw_line)
            if data.get("id") == 2:
                return self._extract_structured(data)
        raise RuntimeError("No tools/call JSON-RPC response received over stdio")

    @staticmethod
    def _parse_sse_jsonrpc(text: str, expected_id: Any = None) -> Dict[str, Any]:
        events: List[Dict[str, Any]] = []
        data_buf: List[str] = []
        for raw_line in text.splitlines():
            line = raw_line.rstrip("\r")
            if not line.strip():
                if data_buf:
                    joined = "\n".join(data_buf).strip()
                    data_buf.clear()
                    if joined and joined != "[DONE]":
                        try:
                            events.append(json.loads(joined))
                        except Exception:
                            pass
                continue
            if line.startswith("data:"):
                data_buf.append(line[5:].strip())
        if data_buf:
            joined = "\n".join(data_buf).strip()
            if joined and joined != "[DONE]":
                try:
                    events.append(json.loads(joined))
                except Exception:
                    pass
        if expected_id is not None:
            for ev in reversed(events):
                if ev.get("id") == expected_id:
                    return ev
        for ev in reversed(events):
            if "result" in ev or "error" in ev:
                return ev
        if events:
            return events[-1]
        raise RuntimeError("Empty SSE stream from MCP server")

    @staticmethod
    def _extract_structured(rpc_resp: Dict[str, Any]) -> Dict[str, Any]:
        if "error" in rpc_resp and rpc_resp["error"]:
            raise RemoteMCPToolError(rpc_resp["error"].get("message", "Remote MCP error"))
        result_obj = rpc_resp.get("result") or {}
        if result_obj.get("isError"):
            content = result_obj.get("content") or []
            parts = [
                str(c.get("text") or "").strip()
                for c in content
                if isinstance(c, dict) and str(c.get("text") or "").strip()
            ]
            msg = " — ".join(parts) if parts else "Remote MCP tool error"
            raise RemoteMCPToolError(msg)
        if result_obj.get("structuredContent") is not None:
            return result_obj["structuredContent"]
        content = result_obj.get("content") or []
        if content and content[0].get("text"):
            raw_text = content[0]["text"]
            try:
                return json.loads(raw_text)
            except Exception:
                return {"text": raw_text}
        return result_obj

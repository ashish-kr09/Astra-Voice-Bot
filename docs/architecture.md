# Architecture

This document expands the README architecture and documents phase boundaries and data flow.

## Event bus contract

Events are typed envelopes (`astra.bus.events.Event`) with:
- `id`: UUID
- `type`: namespaced string (`brain.request`, `tool.result`, etc.)
- `ts`: UTC timestamp
- `source`: emitting service
- `session_id`: optional conversation session
- `payload`: JSON-serializable data

Two implementations ship in Phase 0:
- `MemoryBus`: in-process asyncio queues, zero infra, ideal for local/dev/tests.
- `RedisBus`: Redis pub/sub adapter for multi-process deployments.

## Request lifecycle (Phase 1)

1. UI sends `POST /api/chat` or WebSocket message.
2. `Runtime` orchestrates dependency injection: settings, bus, memory, tools, permissions, audit, LLM provider.
3. `Orchestrator.handle()`:
   - publishes `brain.request`
   - appends user message to short-term memory
   - chooses model via `ModelRouter`
   - calls LLM with tool specs
   - if tool calls: executes each via `ToolExecutor`, appends `tool` messages, loops until final text
   - publishes `brain.response`
4. `ToolExecutor`:
   - checks permission tier
   - runs the tool with a `ToolContext`
   - audits inputs/outputs/timing
   - logs structured events

## Phase map

| Phase | Delivered here | Notes |
|---|---|---|
| 0 | Scaffold, config, logging, event bus, CI, Docker, Makefile | Complete |
| 1 | Text agent, tool calling, 5 tools, REST + WS API, React dashboard, tests + evals | Complete |
| 2 | Memory service (vector/profile/RAG/consolidation) | Interfaces present; implementations in Phase 2 |
| 3 | Voice pipeline | Interfaces present; adapters in Phase 3 |
| 4 | Desktop overlay + full dashboard | Web dashboard foundation present |
| 5 | Gmail/Calendar/Spotify, vision, proactive | Interfaces present |
| 6 | Hardening beyond current permission/audit baseline | Builds on Phase 1 permissions/audit |
| 7 | Latency, caching, packaging | Later |

## Latency targets

- Conversational turn: p50 < 2s (fast model routed), p95 < 5s.
- Tool turn: depends on tool; per-stage timings recorded via structured logs (`latency_ms`).

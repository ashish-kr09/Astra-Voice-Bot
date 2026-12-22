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

## Request lifecycle (Phase 1 + Phase 2)

1. UI sends `POST /api/chat` or WebSocket message.
2. `Runtime` orchestrates dependency injection: settings, bus, memory, vector store, profile, RAG,
   consolidator, tools, permissions, audit, LLM provider.
3. `Orchestrator.handle()`:
   - publishes `brain.request`
   - appends user message to short-term memory
   - detects the message language offline (`detect_language`) and adds same-language guidance
     (or a pinned `ASTRA_REPLY_LANGUAGE`), including Hinglish and script-based detection
   - builds the system prompt from the configured persona (`ASTRA_PERSONA_TONE`,
     `ASTRA_PERSONA_INSTRUCTIONS`) and appends profile, conversation, and document recall within
     `ASTRA_CONTEXT_TOKEN_BUDGET` (labelled as untrusted reference data)
   - chooses model via `ModelRouter`
   - calls LLM with tool specs, `ASTRA_LLM_TEMPERATURE`, and `ASTRA_LLM_MAX_TOKENS`
   - sums reported `input_tokens` / `output_tokens` across tool-calling steps
   - if tool calls: executes each via `ToolExecutor`, appends `tool` messages, loops until final text
   - consolidates the turn into long-term memory and profile facts
   - returns detected `language` / `language_name` alongside token usage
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
| 2 | Memory service (SQLite vector/profile/RAG/consolidation), token accounting, persona controls, multilingual language detection + same-language replies | Complete; serverless deployments use ephemeral `/tmp` storage |
| 3 | Voice pipeline (wake word, VAD, STT, TTS, streaming, barge-in) | Interfaces present; adapters in Phase 3 |
| 3 | Voice pipeline | Interfaces present; adapters in Phase 3 |
| 4 | Desktop overlay + full dashboard | Web dashboard foundation present |
| 5 | Gmail/Calendar/Spotify, vision, proactive | Interfaces present |
| 6 | Hardening beyond current permission/audit baseline | Builds on Phase 1 permissions/audit |
| 7 | Latency, caching, packaging | Later |

## Latency targets

- Conversational turn: p50 < 2s (fast model routed), p95 < 5s.
- Tool turn: depends on tool; per-stage timings recorded via structured logs (`latency_ms`).

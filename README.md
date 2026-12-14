# Astra

A JARVIS-style personal AI assistant: always-on, voice-first, multimodal, with long-term memory, tool use, and the ability to take real actions on your computer and online services.

**Status:** Phase 0 + Phase 1 implemented (scaffold, event bus, config/logging, text agent with tool calling, 5 core tools, tests, CI). Later phases have clean interfaces and service boundaries ready for expansion.

[![Deploy with Vercel](https://vercel.com/button)](https://vercel.com/new/clone?repository-url=https%3A%2F%2Fgithub.com%2Fashish-kr09%2FAstra-Voice-Bot&project-name=astra-voice-bot&env=ASTRA_ANTHROPIC_API_KEY&envDescription=Claude%20API%20key%20for%20Astra%20chat)

## Architecture

```mermaid
flowchart LR
    subgraph UI[UI Layer]
        Desk[Desktop Overlay\nTauri/Electron]
        Dash[React Dashboard]
        Tray[System Tray]
    end

    subgraph API[FastAPI Gateway]
        WS[WebSocket / Streaming]
        REST[REST API]
    end

    subgraph Bus[Async Event Bus\nasyncio + Redis/NATS adapter]
        E1[audio.*]
        E2[stt.*]
        E3[brain.*]
        E4[tool.*]
        E5[memory.*]
        E6[tts.*]
        E7[vision.*]
        E8[proactive.*]
    end

    subgraph Services[Independent Services]
        Audio[Audio I/O\nwake word / VAD / AEC / barge-in]
        STT[STT\nfaster-whisper streaming]
        Brain[Brain / Orchestrator\nplanner + router + agent loop]
        Mem[Memory Service\nbuffer + vector + profile + RAG]
        Tools[Tool/Skill Service\nplugins + permissions + audit]
        TTS[TTS\nstreaming Piper/edge-tts]
        Vision[Vision\nscreen/webcam/OCR]
        Proactive[Proactive Engine\nscheduler + triggers]
    end

    subgraph External[External]
        Claude[Anthropic Claude API]
        Ollama[Ollama local fallback]
        Google[Google APIs]
        Web[Web / Search]
        HA[Home Assistant / MQTT]
    end

    UI <--> API
    API <--> Bus
    Audio <--> Bus
    STT <--> Bus
    Brain <--> Bus
    Mem <--> Bus
    Tools <--> Bus
    TTS <--> Bus
    Vision <--> Bus
    Proactive <--> Bus

    Brain --> Claude
    Brain --> Ollama
    Tools --> Web
    Tools --> Google
    Tools --> HA
    Mem -->|ChromaDB/Qdrant| Mem
    Mem -->|SQLite/Postgres| Mem
```

### Service boundaries

| Service | Responsibility | Key events |
|---|---|---|
| Audio I/O | Mic capture, wake word, VAD, noise suppression, AEC, barge-in | `audio.wake`, `audio.frame`, `audio.barge_in` |
| STT | Streaming transcription, partial/final results, language detect | `stt.partial`, `stt.final` |
| Brain | Agent loop, tool calling, planning, model routing, persona | `brain.request`, `brain.response`, `brain.stream` |
| Memory | Short/long-term memory, profile, RAG, consolidation | `memory.store`, `memory.recall`, `memory.consolidated` |
| Tools | Plugin registry, schema validation, permission checks, execution, audit | `tool.call`, `tool.result`, `tool.confirm` |
| TTS | Sentence-by-sentence streaming synthesis, voice/emotion control | `tts.speak`, `tts.chunk`, `tts.done` |
| Vision | Screen/webcam capture, OCR, visual Q&A | `vision.capture`, `vision.describe` |
| Proactive | Cron/interval triggers, briefings, reminders, alerts | `proactive.trigger`, `proactive.briefing` |

### Design principles
- **Event-driven modularity:** services communicate only via typed events; any service can be replaced.
- **Provider-agnostic LLM:** a single `LLMProvider` interface with Anthropic and Ollama implementations; router picks fast/strong model per request.
- **Local-first:** audio, memory, and logs stay on disk; cloud calls are explicit and can be disabled by privacy mode.
- **Safety by default:** tiered permissions, confirmation for destructive/external actions, sandboxed execution, audited tool calls.

## Folder structure

```text
Voice bot/
  .github/workflows/ci.yml
  .gitignore
  .env.example
  .pre-commit-config.yaml
  Makefile
  docker-compose.yml
  vercel.json                  # Vercel build/route configuration
  requirements.txt             # Vercel Python serverless dependencies
  api/
    index.py                   # FastAPI ASGI serverless handler
  README.md
  docs/
    architecture.md
    plugin-authoring.md
    demo-script.md
  backend/
    pyproject.toml
    Dockerfile
    src/astra/
      __init__.py
      main.py                  # FastAPI app + service wiring
      config.py                # pydantic-settings
      logging.py               # structured logging
      bus/
        __init__.py
        events.py              # typed event models
        base.py                # bus interface
        memory_bus.py          # in-process asyncio bus
        redis_bus.py           # Redis pub/sub adapter
      core/
        __init__.py
        orchestrator.py        # agent loop, planner, routing
        persona.py             # system prompt / persona
        permissions.py         # tiered permission checks
        audit.py               # tool-call audit log
        router.py              # fast/strong model routing
      llm/
        __init__.py
        base.py                # provider interface
        anthropic_provider.py  # Claude implementation
        ollama_provider.py     # local fallback
        types.py               # message/tool types
      tools/
        __init__.py
        base.py                # Tool protocol, schema, permission
        registry.py            # discovery/registration
        executor.py            # validation, permission, audit, run
        builtin/
          __init__.py
          time_tool.py
          web_search.py
          open_app.py
          notes.py
          reminders.py
      memory/
        __init__.py
        short_term.py          # conversation buffer
        vector_store.py        # ChromaDB/Qdrant adapter
        profile_store.py       # SQLite profile/facts
        rag.py                 # document ingest + retrieval
        consolidation.py       # nightly summarization/dedupe
      audio/
        __init__.py
        service.py             # capture pipeline coordinator
        wakeword.py            # openWakeWord/Porcupine adapter
        vad.py                 # Silero VAD adapter
        io.py                  # mic/speaker stream
      vision/
        __init__.py
        service.py             # screen/webcam capture + VLM
      proactive/
        __init__.py
        engine.py              # scheduler/triggers
      api/
        __init__.py
        app.py                 # FastAPI factory
        routes/
          __init__.py
          chat.py              # chat + streaming WS
          health.py
          tools.py
          memory.py
          settings.py
      services/
        __init__.py
        runtime.py             # wires services for local run
    tests/
      conftest.py
      unit/
        test_bus.py
        test_config.py
        test_tools_time.py
        test_tools_notes.py
        test_tools_reminders.py
        test_tools_web_search.py
        test_tools_open_app.py
        test_permissions.py
        test_memory_short_term.py
        test_orchestrator.py
      integration/
        test_api_chat.py
      eval/
        eval_commands.json
        test_eval_commands.py
  frontend/
    package.json
    tsconfig.json
    vite.config.ts
    index.html
    Dockerfile
    src/
      main.tsx
      App.tsx
      styles.css
      api/client.ts
      components/Chat.tsx
      components/ToolFeed.tsx
      components/StatusBar.tsx
```

## Setup

### Prerequisites
- Python 3.11+
- Node.js 20+
- (Optional) Redis, Ollama, Docker

### Backend (local)
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
cp ../.env.example ../.env  # then edit keys
uvicorn astra.main:app --reload --port 8010
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

### Docker
```bash
docker compose up --build
```

### Make targets
```bash
make dev      # run backend + frontend dev instructions
make test     # run backend tests
make lint     # ruff + mypy
make eval     # run eval command set
```

## Deploy to Vercel

The repository is Vercel-ready. `vercel.json` builds the React dashboard and deploys the
FastAPI backend as a native Python ASGI serverless function at `/api/*`.

### Dashboard deploy

1. Push this repository to GitHub.
2. In Vercel, choose **Add New → Project** and import that repository.
3. Keep the repository root as the project root. Vercel will read `vercel.json`.
4. Add this environment variable:
   - `ASTRA_ANTHROPIC_API_KEY` — your Claude API key
5. Optional environment variables:
   - `ASTRA_ASSISTANT_NAME` — default `Astra`
   - `ASTRA_USER_NAME` — default `User`
   - `ASTRA_ANTHROPIC_MODEL`
   - `ASTRA_ANTHROPIC_FAST_MODEL`
   - `ASTRA_LOG_LEVEL`
6. Click **Deploy**.

### CLI deploy

```bash
npm install -g vercel
vercel login
vercel link
vercel env add ASTRA_ANTHROPIC_API_KEY
vercel --prod
```

### Vercel runtime notes

- Use `http://127.0.0.1:8010` locally; on Vercel the frontend calls same-origin `/api/*`.
- `ASTRA_DATA_DIR` defaults to `/tmp` on Vercel. Notes, reminders, memory, and audit logs
  are therefore ephemeral there. For durable storage, use a hosted database in a later phase.
- WebSocket chat (`/ws/chat`) is for the local runtime. Vercel serverless functions do not
  support long-lived WebSockets; REST chat (`POST /api/chat`) works.
- Always-on audio, wake word, computer control, and desktop integrations require the local
  desktop runtime, not Vercel serverless functions.

## Configuration
See `.env.example`. Key settings:
- `ASTRA_ASSISTANT_NAME` - assistant name (default: Astra)
- `ASTRA_LLM_PROVIDER` - `anthropic` or `ollama`
- `ASTRA_ANTHROPIC_API_KEY` - Claude API key
- `ASTRA_ANTHROPIC_MODEL` / `ASTRA_ANTHROPIC_FAST_MODEL` - strong/fast models
- `ASTRA_OLLAMA_BASE_URL` / `ASTRA_OLLAMA_MODEL` - local fallback
- `ASTRA_PRIVACY_MODE` - disables cloud calls and mic
- `ASTRA_DATA_DIR` - local data/logs/memory location

## Phase roadmap
- [x] Phase 0: repo scaffold, config, event bus, logging, CI
- [x] Phase 1: text-only agent with tool calling + 5 core tools
- [ ] Phase 2: memory (short-term, long-term vector, profile) + document RAG
- [ ] Phase 3: voice pipeline (wake word, VAD, STT, TTS, streaming, barge-in)
- [ ] Phase 4: desktop UI with orb visualizer and dashboard
- [ ] Phase 5: Gmail/Calendar/Spotify plugins, vision, proactive engine
- [ ] Phase 6: permissions system, audit log, sandboxing, hardening
- [ ] Phase 7: optimization (latency, caching, model routing), packaging

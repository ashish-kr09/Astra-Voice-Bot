# Demo script (Phase 1)

Use this to exercise the text-only assistant.

## Start

```bash
# Terminal 1
cd backend
cp ../.env.example ../.env   # set ASTRA_ANTHROPIC_API_KEY
uvicorn astra.main:app --reload --port 8000

# Terminal 2
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

## Commands to try

1. "What time is it?" -> `get_time`
2. "Search the web for the latest Python release notes." -> `web_search`
3. "Open https://github.com" -> `open_app`
4. "Take a note: buy milk and eggs." -> `notes`
5. "Show my notes." -> `notes`
6. "Remind me in 1 minute to stretch." -> `reminders`
7. "List my reminders." -> `reminders`
8. "Hello, who are you?" -> no tools, persona response

## Multilingual demo

Astra detects the language of each message and replies in the same language (including Hinglish):

1. "नमस्ते, तुम कौन हो?" -> `language: hi`, Hindi reply
2. "bhai kaise ho, sab theek?" -> `language: hi-Latn`, Hinglish reply
3. "hola, ¿cómo estás?" -> `language: es`, Spanish reply
4. "你好，你是谁？" -> `language: zh`, Chinese reply
5. "what time is it?" -> `language: en`, English reply with `get_time`

Pin replies to one language with `ASTRA_REPLY_LANGUAGE=hi` (or `es`, `en`, ...); leave it as
`auto` to follow the user's language. Inspect detection with:

```bash
curl -s http://localhost:8000/api/languages/detect \
  -H 'Content-Type: application/json' \
  -d '{"text":"bhai kaise ho?"}'
```

## Safety demo

Use a destructive tool (added in later phases) to see confirmation flow:
- Tool returns `requires_confirmation`.
- Assistant tells you to reply `confirm <confirmation_id>`.
- Re-run the command with `confirmed: true` (REST) or `confirmed` flag (WebSocket).

## API demo with curl

```bash
curl -s http://localhost:8000/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"text":"what time is it?"}'
```

## Tests / evals

```bash
make test
make eval
```

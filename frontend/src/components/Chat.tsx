import { useState } from 'react'
import { sendChat, type ChatResponse, type ToolCall } from '../api/client'
import { MemoryPanel } from './MemoryPanel'
import { ToolFeed } from './ToolFeed'

type Msg = { role: 'user' | 'assistant'; text: string; meta?: string }

export function Chat() {
  const [messages, setMessages] = useState<Msg[]>([
    { role: 'assistant', text: "Hi. I'm Astra. Talk to me in your language — English, हिंदी, Hinglish, or any other language — and I'll reply in the same one. Ask me to check the time, search the web, open an app, or manage notes and reminders." }
  ])
  const [input, setInput] = useState('')
  const [sessionId, setSessionId] = useState<string | undefined>(undefined)
  const [busy, setBusy] = useState(false)
  const [toolCalls, setToolCalls] = useState<ToolCall[]>([])
  const [memoryOpen, setMemoryOpen] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function onSend() {
    const text = input.trim()
    if (!text || busy) return
    setError(null)
    setInput('')
    setMessages((m) => [...m, { role: 'user', text }])
    setBusy(true)
    try {
      const res: ChatResponse = await sendChat(text, sessionId)
      setSessionId(res.session_id)
      const metaParts = [
        res.language_name && res.language !== 'en' ? `${res.language_name} (${res.language})` : null,
        res.model ?? null,
        typeof res.latency_ms === 'number' ? `${Math.round(res.latency_ms)}ms` : null,
        typeof res.total_tokens === 'number' ? `${res.total_tokens} tok` : null
      ].filter(Boolean)
      setMessages((m) => [...m, { role: 'assistant', text: res.text, meta: metaParts.join(' · ') || undefined }])
      if (res.tool_calls?.length) setToolCalls((prev) => [...res.tool_calls, ...prev].slice(0, 20))
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="layout">
      <main className="chat-panel">
        <div className="messages">
          {messages.map((m, i) => (
            <div key={i} className={`msg msg-${m.role}`}>
              <div className="msg-role">{m.role === 'user' ? 'You' : 'Astra'}</div>
              <div className="msg-text">{m.text}</div>
              {m.meta ? <div className="msg-meta">{m.meta}</div> : null}
            </div>
          ))}
          {busy ? <div className="msg msg-assistant"><div className="msg-role">Astra</div><div className="msg-text muted">Thinking...</div></div> : null}
        </div>
        {error ? <div className="error-banner">{error}</div> : null}
        <div className="composer">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter') void onSend() }}
            placeholder="Ask Astra in any language... (English, हिंदी, Hinglish, Español...)"
            disabled={busy}
          />
          <button onClick={() => void onSend()} disabled={busy || !input.trim()}>
            Send
          </button>
        </div>
      </main>
      <aside className="side-panel">
        <h3>Tool activity</h3>
        <ToolFeed toolCalls={toolCalls} />
        <MemoryPanel open={memoryOpen} onToggle={() => setMemoryOpen((open) => !open)} />
        <p className="muted small">
          Phase 2 dashboard: chat, tool feed, and a browser for long-term memory, profile facts, and indexed documents.
        </p>
      </aside>
    </div>
  )
}

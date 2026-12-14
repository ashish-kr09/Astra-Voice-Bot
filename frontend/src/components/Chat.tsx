import { useState } from 'react'
import { sendChat, type ChatResponse, type ToolCall } from '../api/client'
import { ToolFeed } from './ToolFeed'

type Msg = { role: 'user' | 'assistant'; text: string }

export function Chat() {
  const [messages, setMessages] = useState<Msg[]>([
    { role: 'assistant', text: "Hi. I'm Astra. Ask me to check the time, search the web, open an app, or manage notes and reminders." }
  ])
  const [input, setInput] = useState('')
  const [sessionId, setSessionId] = useState<string | undefined>(undefined)
  const [busy, setBusy] = useState(false)
  const [toolCalls, setToolCalls] = useState<ToolCall[]>([])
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
      setMessages((m) => [...m, { role: 'assistant', text: res.text }])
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
            placeholder="Ask Astra... (e.g. 'remind me in 10 minutes to stretch')"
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
        <p className="muted small">
          Phase 1 dashboard: chat + tool feed. Memory browser, plugin manager, and voice visualizer land in later phases.
        </p>
      </aside>
    </div>
  )
}

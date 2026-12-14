import type { ToolCall } from '../api/client'

export function ToolFeed({ toolCalls }: { toolCalls: ToolCall[] }) {
  if (!toolCalls.length) {
    return <div className="muted">No tool calls yet.</div>
  }
  return (
    <div className="tool-feed">
      {toolCalls.map((t, i) => (
        <div key={`${t.name}-${i}`} className={`tool-item ${t.ok ? 'ok' : 'err'}`}>
          <div className="tool-name">{t.name}</div>
          <div className="tool-meta">
            {t.ok ? 'ok' : 'error'}{typeof t.latency_ms === 'number' ? ` · ${t.latency_ms.toFixed(0)}ms` : ''}
          </div>
          {t.error ? <div className="tool-error">{t.error}</div> : null}
        </div>
      ))}
    </div>
  )
}

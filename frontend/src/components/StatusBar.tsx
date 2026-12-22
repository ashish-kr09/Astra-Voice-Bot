import { useEffect, useState } from 'react'
import { getSettings } from '../api/client'

export function StatusBar() {
  const [settings, setSettings] = useState<Record<string, unknown> | null>(null)

  useEffect(() => {
    getSettings().then(setSettings).catch(() => setSettings(null))
  }, [])

  const name = (settings?.assistant_name as string) || 'Astra'
  const model = (settings?.model as string) || 'not configured'
  const privacy = settings?.privacy_mode ? 'on' : 'off'
  const maxTokens = settings?.llm_max_tokens
  const tone = settings?.persona_tone as string | undefined
  const replyLanguage = (settings?.reply_language as string) || 'auto'

  return (
    <div className="status-bar">
      <div className="brand">
        <div className="orb orb-idle" aria-hidden />
        <div>
          <div className="brand-name">{name}</div>
          <div className="brand-sub">Personal AI assistant</div>
        </div>
      </div>
      <div className="status-meta">
        <span className="pill">model: {model}</span>
        <span className="pill">max tokens: {typeof maxTokens === 'number' ? maxTokens : '—'}</span>
        {tone ? <span className="pill">tone: {tone}</span> : null}
        <span className="pill">language: {replyLanguage}</span>
        <span className="pill">privacy: {privacy}</span>
      </div>
    </div>
  )
}

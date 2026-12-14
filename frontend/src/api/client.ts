export type ToolCall = {
  name: string
  ok: boolean
  output?: unknown
  error?: string | null
  requires_confirmation?: boolean
  confirmation_id?: string | null
  latency_ms?: number
}

export type ChatResponse = {
  session_id: string
  text: string
  tool_calls: ToolCall[]
  model?: string | null
  latency_ms?: number
}

const API_BASE = import.meta.env.VITE_API_BASE ?? ''

export async function sendChat(text: string, sessionId?: string): Promise<ChatResponse> {
  const res = await fetch(`${API_BASE}/api/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, session_id: sessionId })
  })
  if (!res.ok) {
    const msg = await res.text()
    throw new Error(msg || `Request failed: ${res.status}`)
  }
  return res.json()
}

export async function getTools(): Promise<{ tools: Array<{ name: string; description: string; permission_tier: string }> }> {
  const res = await fetch(`${API_BASE}/api/tools`)
  return res.json()
}

export async function getSettings(): Promise<Record<string, unknown>> {
  const res = await fetch(`${API_BASE}/api/settings`)
  return res.json()
}

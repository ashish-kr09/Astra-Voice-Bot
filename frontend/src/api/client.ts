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
  input_tokens?: number | null
  output_tokens?: number | null
  total_tokens?: number | null
  language?: string
  language_name?: string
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

export type MemoryItem = {
  id: string
  text: string
  metadata: Record<string, unknown>
  source: string
  created_at: string
  score?: number
}

export type ProfileFact = {
  key: string
  value: string
  confidence: number
  source: string
  updated_at: string
}

export type RagDocument = {
  source: string
  chunks: number
  updated_at: string
}

export type SearchResult = {
  kind: 'memory' | 'document' | 'profile'
  id?: string
  key?: string
  source?: string
  text?: string
  value?: string
  score?: number
}

async function jsonRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init)
  if (!res.ok) {
    const msg = await res.text()
    throw new Error(msg || `Request failed: ${res.status}`)
  }
  return res.json() as Promise<T>
}

export async function getLongTermMemory(limit = 50, query = ''): Promise<{ items: MemoryItem[]; count: number }> {
  const params = new URLSearchParams({ limit: String(limit) })
  if (query) params.set('query', query)
  return jsonRequest(`/api/memory/long-term?${params.toString()}`)
}

export async function deleteMemoryItem(id: string): Promise<void> {
  await jsonRequest(`/api/memory/long-term/${encodeURIComponent(id)}`, { method: 'DELETE' })
}

export async function getProfile(): Promise<{ facts: ProfileFact[] }> {
  return jsonRequest('/api/memory/profile')
}

export async function putProfileFact(fact: { key: string; value: string; confidence?: number; source?: string }): Promise<{ fact: ProfileFact | null }> {
  return jsonRequest('/api/memory/profile', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(fact)
  })
}

export async function deleteProfileFact(key: string): Promise<void> {
  await jsonRequest(`/api/memory/profile/${encodeURIComponent(key)}`, { method: 'DELETE' })
}

export async function getDocuments(): Promise<{ documents: RagDocument[]; config: Record<string, unknown> }> {
  return jsonRequest('/api/memory/documents')
}

export async function ingestDocumentText(source: string, text: string): Promise<{ source: string; chunks: number }> {
  return jsonRequest('/api/memory/documents/text', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ source, text })
  })
}

export async function ingestDocumentPath(path: string, recursive = false): Promise<Record<string, unknown>> {
  return jsonRequest('/api/memory/documents/ingest', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ path, recursive })
  })
}

export async function deleteDocument(source: string): Promise<void> {
  await jsonRequest(`/api/memory/documents/${encodeURIComponent(source)}`, { method: 'DELETE' })
}

export async function searchMemory(q: string, scope: 'all' | 'conversation' | 'document' | 'profile' = 'all', limit = 10): Promise<{ results: SearchResult[] }> {
  const params = new URLSearchParams({ q, scope, limit: String(limit) })
  return jsonRequest(`/api/memory/search?${params.toString()}`)
}

export async function runConsolidation(): Promise<{ counts: Record<string, number> }> {
  return jsonRequest('/api/memory/consolidate', { method: 'POST' })
}

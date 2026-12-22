import { useCallback, useEffect, useState } from 'react'
import {
  deleteDocument,
  deleteMemoryItem,
  deleteProfileFact,
  getDocuments,
  getLongTermMemory,
  getProfile,
  ingestDocumentPath,
  ingestDocumentText,
  putProfileFact,
  runConsolidation,
  searchMemory,
  type MemoryItem,
  type ProfileFact,
  type RagDocument,
  type SearchResult
} from '../api/client'

type Tab = 'memories' | 'profile' | 'documents' | 'search'

export function MemoryPanel({ open, onToggle }: { open: boolean; onToggle: () => void }) {
  const [tab, setTab] = useState<Tab>('memories')
  const [memories, setMemories] = useState<MemoryItem[]>([])
  const [memoryCount, setMemoryCount] = useState(0)
  const [facts, setFacts] = useState<ProfileFact[]>([])
  const [documents, setDocuments] = useState<RagDocument[]>([])
  const [results, setResults] = useState<SearchResult[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const [factKey, setFactKey] = useState('')
  const [factValue, setFactValue] = useState('')
  const [docSource, setDocSource] = useState('')
  const [docText, setDocText] = useState('')
  const [docPath, setDocPath] = useState('')
  const [query, setQuery] = useState('')
  const [scope, setScope] = useState<'all' | 'conversation' | 'document' | 'profile'>('all')

  const refresh = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const [memoryData, profileData, documentData] = await Promise.all([
        getLongTermMemory(50),
        getProfile(),
        getDocuments()
      ])
      setMemories(memoryData.items)
      setMemoryCount(memoryData.count)
      setFacts(profileData.facts)
      setDocuments(documentData.documents)
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (open) void refresh()
  }, [open, refresh])

  async function act(action: () => Promise<unknown>) {
    try {
      setError(null)
      await action()
      await refresh()
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    }
  }

  async function doSearch() {
    try {
      setError(null)
      const data = await searchMemory(query, scope)
      setResults(data.results)
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    }
  }

  return (
    <div className="memory-panel">
      <button className="memory-toggle" onClick={onToggle}>
        {open ? 'Hide memory browser' : `Browse memory (${memoryCount} facts)`}
      </button>

      {open ? (
        <div className="memory-body">
          <div className="memory-tabs">
            {(['memories', 'profile', 'documents', 'search'] as Tab[]).map((name) => (
              <button
                key={name}
                className={tab === name ? 'active' : ''}
                onClick={() => setTab(name)}
              >
                {name}
              </button>
            ))}
          </div>

          {error ? <div className="error-banner">{error}</div> : null}
          {loading ? <div className="muted small">Loading memory...</div> : null}

          {tab === 'memories' ? (
            <div className="memory-section">
              <button className="memory-action" onClick={() => void act(() => runConsolidation())}>
                Consolidate now
              </button>
              {memories.length === 0 ? <p className="muted small">No long-term memories yet.</p> : null}
              {memories.map((item) => (
                <div key={item.id} className="memory-row">
                  <div className="memory-row-text">{item.text}</div>
                  <div className="memory-meta">{item.source} · {new Date(item.created_at).toLocaleString()}</div>
                  <button className="memory-delete" onClick={() => void act(() => deleteMemoryItem(item.id))}>
                    Delete
                  </button>
                </div>
              ))}
            </div>
          ) : null}

          {tab === 'profile' ? (
            <div className="memory-section">
              <div className="memory-form">
                <input value={factKey} onChange={(e) => setFactKey(e.target.value)} placeholder="key (e.g. name)" />
                <input value={factValue} onChange={(e) => setFactValue(e.target.value)} placeholder="value" />
                <button
                  disabled={!factKey.trim() || !factValue.trim()}
                  onClick={() => void act(async () => {
                    await putProfileFact({ key: factKey.trim(), value: factValue.trim() })
                    setFactKey('')
                    setFactValue('')
                  })}
                >
                  Save
                </button>
              </div>
              {facts.length === 0 ? <p className="muted small">No profile facts yet.</p> : null}
              {facts.map((fact) => (
                <div key={fact.key} className="memory-row">
                  <div className="memory-row-text"><strong>{fact.key}</strong>: {fact.value}</div>
                  <div className="memory-meta">{fact.source} · confidence {fact.confidence.toFixed(2)}</div>
                  <button className="memory-delete" onClick={() => void act(() => deleteProfileFact(fact.key))}>
                    Delete
                  </button>
                </div>
              ))}
            </div>
          ) : null}

          {tab === 'documents' ? (
            <div className="memory-section">
              <div className="memory-form stacked">
                <input value={docSource} onChange={(e) => setDocSource(e.target.value)} placeholder="document name" />
                <textarea value={docText} onChange={(e) => setDocText(e.target.value)} placeholder="paste text to index" rows={3} />
                <button
                  disabled={!docSource.trim() || !docText.trim()}
                  onClick={() => void act(async () => {
                    await ingestDocumentText(docSource.trim(), docText)
                    setDocSource('')
                    setDocText('')
                  })}
                >
                  Index text
                </button>
              </div>
              <div className="memory-form">
                <input value={docPath} onChange={(e) => setDocPath(e.target.value)} placeholder="path inside documents dir" />
                <button disabled={!docPath.trim()} onClick={() => void act(() => ingestDocumentPath(docPath.trim(), true))}>
                  Index path
                </button>
              </div>
              {documents.length === 0 ? <p className="muted small">No indexed documents yet.</p> : null}
              {documents.map((doc) => (
                <div key={doc.source} className="memory-row">
                  <div className="memory-row-text">{doc.source}</div>
                  <div className="memory-meta">{doc.chunks} chunks · {new Date(doc.updated_at).toLocaleString()}</div>
                  <button className="memory-delete" onClick={() => void act(() => deleteDocument(doc.source))}>
                    Delete
                  </button>
                </div>
              ))}
            </div>
          ) : null}

          {tab === 'search' ? (
            <div className="memory-section">
              <div className="memory-form">
                <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="search memory" />
                <select value={scope} onChange={(e) => setScope(e.target.value as typeof scope)}>
                  <option value="all">all</option>
                  <option value="conversation">conversation</option>
                  <option value="document">documents</option>
                  <option value="profile">profile</option>
                </select>
                <button disabled={!query.trim()} onClick={() => void doSearch()}>Search</button>
              </div>
              {results.length === 0 ? <p className="muted small">No matches.</p> : null}
              {results.map((result, index) => (
                <div key={`${result.kind}-${result.id ?? result.key ?? index}`} className="memory-row">
                  <div className="memory-row-text">{result.text ?? result.value}</div>
                  <div className="memory-meta">{result.kind} · {result.source ?? result.key ?? ''}</div>
                </div>
              ))}
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  )
}

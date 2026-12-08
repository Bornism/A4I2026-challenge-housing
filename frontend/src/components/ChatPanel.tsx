import { useEffect, useRef, useState } from 'react'
import { createSession, extractFinalJsonBrief, runTurn } from '../lib/adkClient'
import type { AdkEvent } from '../lib/adkClient'
import type { StabilizationBrief } from '../types/brief'

interface Props {
  appName: string
  userId: string
  onBrief: (brief: StabilizationBrief) => void
}

interface Message {
  role: 'user' | 'agent'
  text: string
  json?: boolean
}

function lastEventText(events: AdkEvent[]): string | null {
  for (let i = events.length - 1; i >= 0; i--) {
    for (const part of events[i].content?.parts ?? []) {
      if (typeof part.text === 'string' && part.text.length > 0) return part.text
    }
  }
  return null
}

function Spinner() {
  return (
    <span className="inline-block h-4 w-4 animate-spin rounded-full border-2 border-slate-500 border-t-sky-400" />
  )
}

export default function ChatPanel({ appName, userId, onBrief }: Props) {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [connectError, setConnectError] = useState(false)
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let cancelled = false
    createSession(appName, userId)
      .then((id) => {
        if (!cancelled) setSessionId(id)
      })
      .catch(() => {
        if (!cancelled) setConnectError(true)
      })
    return () => {
      cancelled = true
    }
  }, [appName, userId])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, loading])

  const canSend = !loading && sessionId !== null && input.trim().length > 0

  async function send() {
    if (!canSend || sessionId === null) return
    const text = input.trim()
    setMessages((m) => [...m, { role: 'user', text }])
    setInput('')
    setLoading(true)
    try {
      const events = await runTurn(appName, userId, sessionId, text)
      const brief = extractFinalJsonBrief(events)
      if (brief !== null) {
        // extractFinalJsonBrief only knows it found parseable JSON text from the final
        // formatter turn -- it cannot itself know the shape. The schema is enforced
        // server-side by the ADK formatter's output_schema=StabilizationBrief, so this
        // cast reflects a contract already validated upstream, not a blind assumption.
        onBrief(brief as StabilizationBrief)
        setMessages((m) => [
          ...m,
          { role: 'agent', text: JSON.stringify(brief, null, 2), json: true },
        ])
      } else {
        const raw = lastEventText(events)
        setMessages((m) => [...m, { role: 'agent', text: raw ?? '(no response)' }])
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err)
      setMessages((m) => [...m, { role: 'agent', text: `Error: ${msg}` }])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      {connectError && (
        <div className="bg-red-700 px-4 py-2 text-sm text-white">
          Could not reach ADK API server -- is `adk api_server` running?
        </div>
      )}
      {!connectError && sessionId === null && (
        <div className="flex items-center gap-2 px-4 py-2 text-xs text-slate-400">
          <Spinner /> connecting...
        </div>
      )}

      <div className="flex-1 space-y-3 overflow-y-auto p-4">
        {messages.map((m, i) => (
          <div key={i} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            <div
              className={`max-w-[85%] rounded-lg px-3 py-2 text-sm ${
                m.role === 'user' ? 'bg-sky-600 text-white' : 'bg-slate-800 text-slate-100'
              }`}
            >
              {m.json ? (
                <pre className="whitespace-pre-wrap break-words text-xs">{m.text}</pre>
              ) : (
                <span className="whitespace-pre-wrap break-words">{m.text}</span>
              )}
            </div>
          </div>
        ))}
        {loading && (
          <div className="flex justify-start">
            <div className="rounded-lg bg-slate-800 px-3 py-2">
              <Spinner />
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <div className="sticky bottom-0 flex gap-2 border-t border-slate-800 bg-slate-950 p-3">
        <input
          className="flex-1 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 outline-none focus:border-sky-500"
          value={input}
          placeholder="Describe the tenant's situation..."
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault()
              void send()
            }
          }}
        />
        <button
          className="rounded-lg bg-sky-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
          disabled={!canSend}
          onClick={() => void send()}
        >
          Send
        </button>
      </div>
    </div>
  )
}

const BASE: string = import.meta.env.VITE_ADK_API_BASE ?? 'http://localhost:8000'

export interface AdkEvent {
  author?: string
  content?: {
    parts?: Array<{ text?: string; functionCall?: unknown; functionResponse?: unknown }>
  }
  actions?: unknown
}

async function postJson(url: string, body: unknown): Promise<unknown> {
  const res = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) {
    const detail = await res.text().catch(() => '')
    throw new Error(`HTTP ${res.status} ${res.statusText}${detail ? `: ${detail.slice(0, 300)}` : ''}`)
  }
  return res.json()
}

export async function createSession(appName: string, userId: string): Promise<string> {
  const data = (await postJson(
    `${BASE}/apps/${encodeURIComponent(appName)}/users/${encodeURIComponent(userId)}/sessions`,
    {},
  )) as { id?: string }
  if (!data || typeof data.id !== 'string') {
    throw new Error('Session response had no id')
  }
  return data.id
}

export async function runTurn(
  appName: string,
  userId: string,
  sessionId: string,
  text: string,
): Promise<AdkEvent[]> {
  const data = await postJson(`${BASE}/run`, {
    app_name: appName,
    user_id: userId,
    session_id: sessionId,
    new_message: { role: 'user', parts: [{ text }] },
  })
  return Array.isArray(data) ? (data as AdkEvent[]) : []
}

export function extractFinalJsonBrief(events: AdkEvent[]): unknown | null {
  for (let i = events.length - 1; i >= 0; i--) {
    const parts = events[i].content?.parts ?? []
    for (const part of parts) {
      if (typeof part.text === 'string') {
        try {
          return JSON.parse(part.text)
        } catch {
          // not JSON, keep looking
        }
      }
    }
  }
  return null
}

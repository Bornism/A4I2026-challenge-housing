import { useState } from 'react'
import ChatPanel from './components/ChatPanel'
import BriefPanel from './components/BriefPanel'
import EquityAuditTab from './components/EquityAuditTab'
import type { StabilizationBrief } from './types/brief'

const APP_NAME = import.meta.env.VITE_APP_NAME ?? 'agent'
const USER_ID = 'intake-desk-user'

type RightTab = 'brief' | 'equity'

export default function App() {
  const [brief, setBrief] = useState<StabilizationBrief | null>(null)
  const [tab, setTab] = useState<RightTab>('brief')

  return (
    <div className="flex h-screen w-full bg-slate-950 text-slate-100">
      <div className="flex w-[40%] min-w-[360px] flex-col border-r border-slate-800">
        <header className="border-b border-slate-800 px-4 py-3">
          <h1 className="text-lg font-semibold">NYC Tenant Stabilization Navigator</h1>
          <p className="text-xs text-slate-400">Track 1 · Today at intake · New York</p>
        </header>
        <ChatPanel appName={APP_NAME} userId={USER_ID} onBrief={setBrief} />
      </div>

      <div className="flex flex-1 flex-col">
        <nav className="flex border-b border-slate-800">
          <button
            className={`px-4 py-3 text-sm font-medium ${
              tab === 'brief' ? 'border-b-2 border-sky-500 text-sky-400' : 'text-slate-400'
            }`}
            onClick={() => setTab('brief')}
          >
            Stabilization Brief
          </button>
          <button
            className={`px-4 py-3 text-sm font-medium ${
              tab === 'equity' ? 'border-b-2 border-sky-500 text-sky-400' : 'text-slate-400'
            }`}
            onClick={() => setTab('equity')}
          >
            Equity Audit
          </button>
        </nav>
        <div className="flex-1 overflow-y-auto">
          {tab === 'brief' ? <BriefPanel brief={brief} /> : <EquityAuditTab />}
        </div>
      </div>
    </div>
  )
}

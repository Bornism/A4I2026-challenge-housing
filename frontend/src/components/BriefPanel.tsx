import { useState } from 'react'
import type { Statute, StabilizationBrief } from '../types/brief'

const CARD = 'bg-slate-900 border border-slate-800 rounded-lg p-4 mb-4'

function clampPct(v: number | undefined | null): number {
  if (v === undefined || v === null || Number.isNaN(v)) return 0
  const p = v <= 1 ? v * 100 : v
  return Math.max(0, Math.min(100, p))
}

function fmt(v: number | undefined | null, digits = 1): string {
  return v === undefined || v === null ? '—' : v.toFixed(digits)
}

function urgencyClass(u?: string): string {
  if (u === 'critical_72h' || u === 'hearing_date_in_past') return 'bg-red-900 text-red-200'
  if (u === 'soon_14d') return 'bg-yellow-900 text-yellow-200'
  return 'bg-slate-800 text-slate-300'
}

function StatuteCard({ statute }: { statute: Statute }) {
  const [expanded, setExpanded] = useState(false)
  const text = statute.protection_text ?? ''
  const long = text.length > 200
  const shown = expanded || !long ? text : text.slice(0, 200) + '…'
  return (
    <div className="mb-3 rounded border border-slate-800 bg-slate-950 p-3 last:mb-0">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-mono font-semibold">{statute.code_citation ?? 'Unknown citation'}</span>
        {statute.possibly_relevant && (
          <span className="rounded bg-sky-900 px-2 py-0.5 text-xs text-sky-200">Possibly relevant</span>
        )}
      </div>
      {statute.ordinance_title && <div className="text-sm text-slate-300">{statute.ordinance_title}</div>}
      {text && (
        <p className="mt-1 text-sm text-slate-400">
          {shown}
          {long && (
            <button
              type="button"
              className="ml-2 text-sky-400 underline"
              onClick={() => setExpanded((e) => !e)}
            >
              {expanded ? 'show less' : 'show more'}
            </button>
          )}
        </p>
      )}
    </div>
  )
}

function Bar({ label, value }: { label: string; value: number | undefined }) {
  return (
    <div className="mb-2">
      <div className="mb-1 text-xs text-slate-400">
        {label}: {value === undefined ? '—' : `${clampPct(value).toFixed(0)}th percentile`}
      </div>
      <div className="h-2 w-full rounded bg-slate-800">
        <div className="h-2 rounded bg-sky-500" style={{ width: `${clampPct(value)}%` }} />
      </div>
    </div>
  )
}

export default function BriefPanel({ brief }: { brief: StabilizationBrief | null }) {
  if (!brief) {
    return (
      <div className="flex h-full items-center justify-center p-6 text-center text-slate-500">
        No brief yet. Describe a tenant intake in the chat to begin.
      </div>
    )
  }

  const programs = [...(brief.relief_programs ?? [])].sort(
    (a, b) => Number(!!b.eligible_now) - Number(!!a.eligible_now),
  )
  const tract = brief.tract_context
  const prov = brief.provenance
  const excluded = brief.excluded_records ?? []

  return (
    <div className="h-full overflow-y-auto p-6">
      {/* 1. Header */}
      <section className={CARD}>
        <div className="flex flex-wrap items-center gap-3">
          <h2 className="text-lg font-semibold">{brief.metro}</h2>
          <span className="text-sm text-slate-300">Hearing: {brief.hearing_date ?? 'Not specified'}</span>
          <span className={`rounded-full px-3 py-0.5 text-xs font-medium ${urgencyClass(brief.urgency)}`}>
            {brief.urgency ?? 'unspecified'}
          </span>
        </div>
      </section>

      {/* 2. Corroborating records */}
      <section className={CARD}>
        <h3 className="mb-3 font-semibold">Corroborating records</h3>
        {brief.corroboration_found ? (
          (brief.corroborating_records ?? []).map((r, i) => (
            <div key={r.request_id ?? i} className="mb-3 border-l-4 border-green-500 bg-slate-950 p-3 last:mb-0">
              <div className="font-mono text-xs">{r.request_id}</div>
              <div className="text-sm">{r.block_address}</div>
              <div className="text-sm text-slate-300">
                {r.raw_complaint_type} · {r.inspection_status}
              </div>
              <div className="text-xs text-slate-400">
                Similarity: {r.similarity === undefined ? '—' : (r.similarity * 100).toFixed(1)}%
              </div>
            </div>
          ))
        ) : (
          <div className="rounded border border-amber-700 bg-amber-950 p-3 text-amber-200">
            {brief.no_corroboration_note ?? 'No corroborating 311 records found.'}
          </div>
        )}
      </section>

      {/* 3. Excluded records */}
      <section className={CARD}>
        <details>
          <summary className="cursor-pointer font-semibold">Excluded records ({excluded.length})</summary>
          <div className="mt-3">
            {excluded.map((r, i) => (
              <div key={r.request_id ?? i} className="mb-3 border-l-4 border-red-800 bg-slate-950 p-3 last:mb-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs">{r.request_id}</span>
                  {r.is_planted_test_case && (
                    <span className="rounded bg-purple-900 px-2 py-0.5 text-xs text-purple-200">
                      PLANTED TEST CASE
                    </span>
                  )}
                </div>
                <div className="text-sm text-slate-300">{r.exclusion_reason}</div>
              </div>
            ))}
          </div>
        </details>
      </section>

      {/* 4. Statutes */}
      <section className={CARD}>
        <h3 className="mb-3 font-semibold">Statutes</h3>
        {(brief.statutes ?? []).map((s, i) => (
          <StatuteCard key={s.code_citation ?? i} statute={s} />
        ))}
      </section>

      {/* 5. Relief programs */}
      <section className={CARD}>
        <h3 className="mb-3 font-semibold">Relief programs</h3>
        {programs.map((p, i) => (
          <div key={p.bulletin_id ?? i} className="mb-3 rounded border border-slate-800 bg-slate-950 p-3 last:mb-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-semibold">{p.program_name}</span>
              {p.eligible_now ? (
                <span className="rounded bg-green-900 px-2 py-0.5 text-xs text-green-200">ELIGIBLE NOW</span>
              ) : (
                <span className="rounded bg-slate-800 px-2 py-0.5 text-xs text-slate-400">NOT ELIGIBLE</span>
              )}
              {p.fast_track_text && (
                <span className="rounded bg-orange-900 px-2 py-0.5 text-xs text-orange-200">FAST TRACK</span>
              )}
            </div>
            <div className="text-sm text-slate-400">{p.administering_agency}</div>
            <p className="mt-1 text-sm text-slate-300">{p.eligibility_reasoning}</p>
            {p.intake_url && (
              <a className="mt-1 inline-block text-sky-400 underline" href={p.intake_url} target="_blank" rel="noreferrer">
                Apply
              </a>
            )}
          </div>
        ))}
      </section>

      {/* 6. Tract context */}
      {tract && (
        <section className={CARD}>
          <h3 className="mb-1 font-semibold">Tract context</h3>
          <div className="mb-3 text-sm text-slate-400">
            {tract.census_tract_geoid} · {tract.county_name}
          </div>
          <Bar label="Rent burden" value={tract.burden_pctile} />
          <div className="mb-3 text-xs text-slate-300">
            Severe burden share: {fmt(tract.severe_burden_share, 2)}
          </div>
          <Bar label="Eviction filings" value={tract.filings_pctile} />
          <div className="mb-3 text-xs text-slate-300">
            Filings per 1,000 renters: {fmt(tract.filings_per_1000_renters, 1)}
          </div>
          {tract.silent_distress && (
            <div className="rounded border border-indigo-700 bg-indigo-950 p-2 text-sm text-indigo-200">
              Possible silent distress: high burden/filings but very few open 311 complaints -- this tract may be
              under-reported.
            </div>
          )}
        </section>
      )}

      {/* 7. Footer */}
      <footer className="mb-4 space-y-2">
        <p className="text-xs italic text-slate-500">{brief.evidence_boundary}</p>
        <p className="text-xs italic text-slate-500">{brief.limits}</p>
        {prov && (
          <dl className="text-xs text-slate-500">
            <dt className="mt-1 font-semibold">Complaints (311)</dt>
            <dd>{prov['311_complaints']}</dd>
            <dt className="mt-1 font-semibold">Tenure and rent burden</dt>
            <dd>{prov.tenure_and_rent_burden}</dd>
            <dt className="mt-1 font-semibold">Eviction filings</dt>
            <dd>{prov.eviction_filings}</dd>
            <dt className="mt-1 font-semibold">Statutes and programs</dt>
            <dd>{prov.statutes_and_programs}</dd>
          </dl>
        )}
      </footer>
    </div>
  )
}

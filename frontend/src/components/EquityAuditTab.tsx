import { useState } from 'react';
import type { EquityAuditRow, EquityAuditSummary } from '../types/equityAudit';
import { mockRunAudit } from '../mocks/equityAuditMock';

type AuditResult = { rows: EquityAuditRow[]; summary: EquityAuditSummary };

interface Props {
  onRunAudit?: () => Promise<AuditResult>;
}

type SortKey = keyof EquityAuditRow;
type SortDir = 'asc' | 'desc';

const HOUSING_COLS: { key: SortKey; label: string }[] = [
  { key: 'census_tract_geoid', label: 'Tract' },
  { key: 'county_name', label: 'County' },
  { key: 'severe_burden_share', label: 'Severe rent burden' },
  { key: 'annual_filings', label: 'Annual filings' },
  { key: 'open_residential_311', label: 'Open residential 311' },
  { key: 'silent_distress', label: 'Silent distress' },
];

const AUDIT_COLS: { key: SortKey; label: string }[] = [
  { key: 'audit_black_share', label: 'audit: Black' },
  { key: 'audit_hispanic_share', label: 'audit: Hispanic' },
  { key: 'audit_asian_share', label: 'audit: Asian' },
  { key: 'audit_indigenous_share', label: 'audit: Indigenous' },
  { key: 'audit_white_share', label: 'audit: White' },
];

const pct = (n: number, digits = 1) => `${(n * 100).toFixed(digits)}%`;

function compare(a: EquityAuditRow, b: EquityAuditRow, key: SortKey): number {
  const x = a[key];
  const y = b[key];
  if (typeof x === 'string' && typeof y === 'string') return x.localeCompare(y);
  return Number(x) - Number(y);
}

function groupPhrase(label: string, flagged: number, unflagged: number, fc: number, uc: number) {
  const rel = flagged > unflagged ? 'higher' : flagged < unflagged ? 'lower' : 'the same';
  return (
    `The ${fc} flagged tract${fc === 1 ? '' : 's'} average ${pct(flagged)} ${label} residents, ` +
    `compared with ${pct(unflagged)} across the ${uc} unflagged tract${uc === 1 ? '' : 's'} ` +
    `(${rel === 'the same' ? 'the same share' : `a ${rel} share among flagged tracts`}).`
  );
}

export default function EquityAuditTab({ onRunAudit }: Props) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<AuditResult | null>(null);
  const [sortKey, setSortKey] = useState<SortKey>('severe_burden_share');
  const [sortDir, setSortDir] = useState<SortDir>('desc');

  const run = async () => {
    setLoading(true);
    setError(null);
    try {
      setResult(await (onRunAudit ?? mockRunAudit)());
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Equity audit failed.');
    } finally {
      setLoading(false);
    }
  };

  const toggleSort = (key: SortKey) => {
    if (key === sortKey) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortKey(key);
      setSortDir('asc');
    }
  };

  const sorted = result
    ? [...result.rows].sort((a, b) => {
        const c = compare(a, b, sortKey);
        return sortDir === 'asc' ? c : -c;
      })
    : [];

  const arrow = (key: SortKey) => (key === sortKey ? (sortDir === 'asc' ? ' ▲' : ' ▼') : '');

  return (
    <div className="bg-slate-950 text-slate-100 min-h-full p-6 space-y-6">
      <header className="space-y-2">
        <h2 className="text-xl font-semibold">Equity audit</h2>
        <p className="text-sm text-slate-400 max-w-3xl">
          This tab queries BigQuery directly, not through the chat agent, and is used only to review
          fairness after the agent has produced its output. Demographics are never fed back into the
          model.
        </p>
      </header>

      <button
        type="button"
        onClick={run}
        disabled={loading}
        className="bg-indigo-600 hover:bg-indigo-700 rounded px-4 py-2 disabled:opacity-60 inline-flex items-center gap-2"
      >
        {loading && (
          <span
            className="inline-block h-4 w-4 rounded-full border-2 border-slate-300 border-t-transparent animate-spin"
            aria-hidden="true"
          />
        )}
        {loading ? 'Running audit…' : 'Run Equity Audit'}
      </button>

      {error && (
        <div role="alert" className="bg-red-950 border border-red-700 text-red-200 rounded p-3 text-sm">
          {error}
        </div>
      )}

      {result && (
        <>
          <section className="bg-slate-900 border border-indigo-700 rounded p-4 space-y-2 text-sm">
            <p>
              {groupPhrase(
                'Black',
                result.summary.flagged_avg_black_share,
                result.summary.unflagged_avg_black_share,
                result.summary.flagged_tract_count,
                result.summary.unflagged_tract_count,
              )}
            </p>
            <p>
              {groupPhrase(
                'Hispanic',
                result.summary.flagged_avg_hispanic_share,
                result.summary.unflagged_avg_hispanic_share,
                result.summary.flagged_tract_count,
                result.summary.unflagged_tract_count,
              )}
            </p>
          </section>

          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-700">
                  {HOUSING_COLS.map((c) => (
                    <th
                      key={c.key}
                      onClick={() => toggleSort(c.key)}
                      className="px-3 py-2 text-sm font-semibold text-slate-200 cursor-pointer select-none whitespace-nowrap"
                    >
                      {c.label}
                      {arrow(c.key)}
                    </th>
                  ))}
                  {AUDIT_COLS.map((c) => (
                    <th
                      key={c.key}
                      onClick={() => toggleSort(c.key)}
                      className="px-3 py-2 text-xs font-normal text-slate-500 cursor-pointer select-none whitespace-nowrap"
                    >
                      {c.label}
                      {arrow(c.key)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {sorted.map((r) => (
                  <tr key={r.census_tract_geoid} className="border-b border-slate-800">
                    <td className="px-3 py-2 font-bold text-base">{r.census_tract_geoid}</td>
                    <td className="px-3 py-2 font-bold text-base">{r.county_name}</td>
                    <td className="px-3 py-2 font-bold text-base">{pct(r.severe_burden_share)}</td>
                    <td className="px-3 py-2 font-bold text-base">{r.annual_filings}</td>
                    <td className="px-3 py-2 font-bold text-base">{r.open_residential_311}</td>
                    <td className="px-3 py-2">
                      <span
                        className={
                          'inline-block rounded px-2 py-0.5 text-sm font-bold ' +
                          (r.silent_distress
                            ? 'bg-indigo-600 text-white'
                            : 'bg-slate-700 text-slate-300')
                        }
                      >
                        {r.silent_distress ? 'Flagged' : 'Not flagged'}
                      </span>
                    </td>
                    {AUDIT_COLS.map((c) => (
                      <td key={c.key} className="px-3 py-2 text-xs text-slate-500">
                        {pct(r[c.key] as number, 0)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <p className="text-sm text-slate-400">
            Housing need alone decides which tracts are flagged; the demographic columns are only the
            audit lens applied afterward and are never an input.
          </p>
        </>
      )}
    </div>
  );
}

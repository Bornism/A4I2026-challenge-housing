// MOCK DATA for frontend dev only -- NOT real BigQuery output.
import type { EquityAuditRow, EquityAuditSummary } from '../types/equityAudit';

const rows: EquityAuditRow[] = [
  {
    census_tract_geoid: '36047051200',
    county_name: 'Kings County',
    severe_burden_share: 0.38,
    annual_filings: 870,
    open_residential_311: 1,
    silent_distress: true,
    audit_black_share: 0.42,
    audit_hispanic_share: 0.3,
    audit_asian_share: 0.08,
    audit_indigenous_share: 0.01,
    audit_white_share: 0.19,
  },
  {
    census_tract_geoid: '36005038100',
    county_name: 'Bronx County',
    severe_burden_share: 0.35,
    annual_filings: 640,
    open_residential_311: 0,
    silent_distress: true,
    audit_black_share: 0.35,
    audit_hispanic_share: 0.52,
    audit_asian_share: 0.03,
    audit_indigenous_share: 0.01,
    audit_white_share: 0.09,
  },
  {
    census_tract_geoid: '36081043700',
    county_name: 'Queens County',
    severe_burden_share: 0.22,
    annual_filings: 310,
    open_residential_311: 5,
    silent_distress: false,
    audit_black_share: 0.12,
    audit_hispanic_share: 0.28,
    audit_asian_share: 0.31,
    audit_indigenous_share: 0.01,
    audit_white_share: 0.28,
  },
  {
    census_tract_geoid: '36061015900',
    county_name: 'New York County',
    severe_burden_share: 0.15,
    annual_filings: 90,
    open_residential_311: 8,
    silent_distress: false,
    audit_black_share: 0.1,
    audit_hispanic_share: 0.18,
    audit_asian_share: 0.17,
    audit_indigenous_share: 0.01,
    audit_white_share: 0.54,
  },
  {
    census_tract_geoid: '36085011800',
    county_name: 'Richmond County',
    severe_burden_share: 0.12,
    annual_filings: 55,
    open_residential_311: 2,
    silent_distress: false,
    audit_black_share: 0.08,
    audit_hispanic_share: 0.15,
    audit_asian_share: 0.12,
    audit_indigenous_share: 0.01,
    audit_white_share: 0.64,
  },
];

// Averages computed from the rows above: 2 flagged, 3 unflagged.
const summary: EquityAuditSummary = {
  flagged_avg_black_share: 0.385,
  unflagged_avg_black_share: 0.1,
  flagged_avg_hispanic_share: 0.41,
  unflagged_avg_hispanic_share: 0.2033,
  flagged_tract_count: 2,
  unflagged_tract_count: 3,
};

export function mockRunAudit(): Promise<{
  rows: EquityAuditRow[];
  summary: EquityAuditSummary;
}> {
  return new Promise((resolve) => {
    setTimeout(() => resolve({ rows: [...rows], summary: { ...summary } }), 900);
  });
}

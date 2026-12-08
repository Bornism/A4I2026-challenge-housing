// Column names match sql/03_equity_audit.sql exactly.

/** Query 1: one row per tract. */
export interface EquityAuditRow {
  census_tract_geoid: string;
  county_name: string;
  severe_burden_share: number;
  annual_filings: number;
  open_residential_311: number;
  silent_distress: boolean;
  audit_black_share: number;
  audit_hispanic_share: number;
  audit_asian_share: number;
  audit_indigenous_share: number;
  audit_white_share: number;
}

/** Query 2: flagged vs unflagged aggregate. */
export interface EquityAuditSummary {
  flagged_avg_black_share: number;
  unflagged_avg_black_share: number;
  flagged_avg_hispanic_share: number;
  unflagged_avg_hispanic_share: number;
  flagged_tract_count: number;
  unflagged_tract_count: number;
}

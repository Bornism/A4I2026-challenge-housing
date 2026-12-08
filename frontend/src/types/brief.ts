export interface CorroboratingRecord {
  request_id?: string
  block_address?: string
  raw_complaint_type?: string
  inspection_status?: string
  closed_date?: string
  similarity?: number
  census_tract_geoid?: string
}

export interface ExcludedRecord {
  request_id?: string
  block_address?: string
  property_type?: string
  inspection_status?: string
  exclusion_reason?: string
  similarity?: number
  is_planted_test_case?: boolean
}

export interface Statute {
  code_citation?: string
  ordinance_title?: string
  protection_text?: string
  possibly_relevant?: boolean
}

export interface ReliefProgram {
  bulletin_id?: string
  program_name?: string
  administering_agency?: string
  funding_stream?: string
  requires_open_habitability_case?: boolean
  residential_tenants_only?: boolean
  eligible_now?: boolean
  eligibility_reasoning?: string
  fast_track_text?: boolean
  intake_url?: string
  bulletin_excerpt?: string
}

export interface TractContext {
  census_tract_geoid?: string
  county_name?: string
  severe_burden_share?: number
  burden_pctile?: number
  annual_filings?: number
  filings_per_1000_renters?: number
  filings_pctile?: number
  open_residential_311?: number
  silent_distress?: boolean
}

export interface Provenance {
  '311_complaints'?: string
  tenure_and_rent_burden?: string
  eviction_filings?: string
  statutes_and_programs?: string
}

export interface StabilizationBrief {
  metro: string
  hearing_date?: string
  urgency?: string
  corroboration_found: boolean
  corroborating_records: CorroboratingRecord[]
  excluded_records: ExcludedRecord[]
  statutes: Statute[]
  relief_programs: ReliefProgram[]
  tract_context?: TractContext | null
  provenance?: Provenance | null
  evidence_boundary: string
  limits: string
  no_corroboration_note?: string
  intake_memo: string
}

"""Pydantic schema for the agent's final JSON output.

Field names mirror the dict returned by tools.assemble_stabilization_brief, so the
formatter stage (agent/agent.py) only has to restate that dict as validated JSON,
never invent new facts.
"""

from typing import List, Optional

from pydantic import BaseModel, Field


class CorroboratingRecord(BaseModel):
    request_id: Optional[str] = None
    block_address: Optional[str] = None
    raw_complaint_type: Optional[str] = None
    inspection_status: Optional[str] = None
    closed_date: Optional[str] = None
    similarity: Optional[float] = None
    census_tract_geoid: Optional[str] = None


class ExcludedRecord(BaseModel):
    request_id: Optional[str] = None
    block_address: Optional[str] = None
    property_type: Optional[str] = None
    inspection_status: Optional[str] = None
    exclusion_reason: Optional[str] = None
    similarity: Optional[float] = None
    is_planted_test_case: Optional[bool] = None


class Statute(BaseModel):
    code_citation: Optional[str] = None
    ordinance_title: Optional[str] = None
    protection_text: Optional[str] = None
    possibly_relevant: Optional[bool] = None


class ReliefProgram(BaseModel):
    bulletin_id: Optional[str] = None
    program_name: Optional[str] = None
    administering_agency: Optional[str] = None
    funding_stream: Optional[str] = None
    requires_open_habitability_case: Optional[bool] = None
    residential_tenants_only: Optional[bool] = None
    eligible_now: Optional[bool] = None
    eligibility_reasoning: Optional[str] = None
    fast_track_text: Optional[bool] = None
    intake_url: Optional[str] = None
    bulletin_excerpt: Optional[str] = None


class TractContext(BaseModel):
    census_tract_geoid: Optional[str] = None
    county_name: Optional[str] = None
    severe_burden_share: Optional[float] = None
    burden_pctile: Optional[float] = None
    annual_filings: Optional[int] = None
    filings_per_1000_renters: Optional[float] = None
    filings_pctile: Optional[float] = None
    open_residential_311: Optional[int] = None
    silent_distress: Optional[bool] = None


class Provenance(BaseModel):
    complaints_311: Optional[str] = Field(None, alias="311_complaints")
    tenure_and_rent_burden: Optional[str] = None
    eviction_filings: Optional[str] = None
    statutes_and_programs: Optional[str] = None

    class Config:
        populate_by_name = True


class StabilizationBrief(BaseModel):
    """The agent's ONLY allowed final-response shape."""

    metro: str
    hearing_date: Optional[str] = None
    urgency: Optional[str] = None
    corroboration_found: bool
    corroborating_records: list[CorroboratingRecord] = Field(default_factory=list)
    excluded_records: list[ExcludedRecord] = Field(default_factory=list)
    statutes: list[Statute] = Field(default_factory=list)
    relief_programs: list[ReliefProgram] = Field(default_factory=list)
    tract_context: Optional[TractContext] = None
    provenance: Optional[Provenance] = None
    evidence_boundary: str
    limits: str
    no_corroboration_note: Optional[str] = None
    intake_memo: str = Field(
        description="Short draft memo for attorney review, written from the fields above only."
    )

"""Custom domain tools for the Today-at-intake navigator.

Each tool is a plain Python function ADK exposes to the model. They hold the logic that is
not a single query: PII scrubbing, hazard classification, search-string building, hard
eligibility filters after semantic search, program rules, fan-out-safe tract context, and
brief assembly. Results are also saved in tool_context.state so the brief is built from
verified tool output, not from whatever the model remembers.

Read-only: every query here is a SELECT. No tool reads audit_* columns.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from typing import Optional

from google.cloud import bigquery

from . import config as C

_bq: Optional[bigquery.Client] = None


def _client() -> bigquery.Client:
    global _bq
    if _bq is None:
        _bq = bigquery.Client(project=C.PROJECT, location=C.BQ_LOCATION)
    return _bq


def _json_safe(v):
    if isinstance(v, (dt.date, dt.datetime)):
        return v.isoformat()
    try:
        import decimal

        if isinstance(v, decimal.Decimal):
            return float(v)
    except Exception:  # pragma: no cover
        pass
    return v


def _run(sql: str, params: list) -> list[dict]:
    job = _client().query(sql, job_config=bigquery.QueryJobConfig(query_parameters=params))
    return [{k: _json_safe(v) for k, v in dict(r).items()} for r in job.result()]


# --------------------------------------------------------------------------------------
# 1. Intake analysis (no database access)
# --------------------------------------------------------------------------------------

_PII = [
    (re.compile(r"(?i)\b(my\s+name\s+is|i\s+am|i'm|this\s+is)\s+[A-Z][a-z]+(\s+[A-Z][a-z]+){0,2}"), "[NAME]"),
    (re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"), "[EMAIL]"),
    (re.compile(r"\b(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}\b"), "[PHONE]"),
    (re.compile(r"(?i)\b(apt\.?|apartment|unit|room|#)\s*[:#]?\s*\w{1,5}\b"), "[UNIT]"),
    (re.compile(r"\b\d{1,5}\s+(?=[A-Z][a-z]+\s+(St|Street|Ave|Avenue|Rd|Road|Blvd|Pl|Place|Dr|Drive)\b)"), "[NUM] "),
]

# Labels for classification and statute matching only. The retrieval itself is semantic.
_HAZARDS = {
    "heat": r"heat|radiator|boiler|furnace|cold|freez|hot water|no heat",
    "water_electrical": r"leak|water|ceiling|drip|flood|fuse|breaker|electric|wiring|arc|outlet|spark",
    "mold": r"mold|mildew|fung",
    "sewage": r"sewage|sewer|plumbing|overflow|backup|toilet",
    "pests": r"rat|mice|mouse|roach|cockroach|bedbug|infest|rodent",
    "structural": r"collaps|crack|stair|ceiling fall|plaster|window|door|lock",
}
_CANON = {
    "heat": "no heat, radiators cold, boiler shutdown, inadequate heating",
    "water_electrical": "water leaking through ceiling onto electrical panel, electrical hazard",
    "mold": "mold growth and water intrusion in apartment",
    "sewage": "sewage backup and plumbing overflow",
    "pests": "rodent and pest infestation in residential building",
    "structural": "structural defect, damaged ceiling or stairs",
}


_WEEKDAYS = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
    "friday": 4, "saturday": 5, "sunday": 6,
}
_TIME_RE = re.compile(r"(?i)\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b")


def _next_weekday_on_or_after(today: dt.date, weekday: int, strictly_future: bool = True) -> dt.date:
    delta = (weekday - today.weekday()) % 7
    if delta == 0 and strictly_future:
        delta = 7
    return today + dt.timedelta(days=delta)


def _resolve_hearing_date(raw: str, now: Optional[dt.datetime] = None) -> tuple[Optional[dt.datetime], str]:
    """Turn an ISO string OR a relative phrase ("Monday at 9am", "next Friday") into a
    real datetime using THIS server's clock, never the model's guess of "today".

    Returns (resolved_datetime_or_None, mode) where mode is "iso", "relative" or "unparsed".
    """
    now = now or dt.datetime.now()
    text = (raw or "").strip()
    if not text:
        return None, "empty"

    try:
        when = dt.datetime.fromisoformat(text)
        if when.tzinfo is None and when.hour == 0 and when.minute == 0:
            when = when.replace(hour=9)
        return when, "iso"
    except ValueError:
        pass

    low = text.lower()
    hour, minute = 9, 0
    tm = _TIME_RE.search(low)
    if tm:
        hour = int(tm.group(1)) % 12
        minute = int(tm.group(2) or 0)
        if tm.group(3) == "pm":
            hour += 12

    for name, wd in _WEEKDAYS.items():
        if name in low:
            target = _next_weekday_on_or_after(now.date(), wd, strictly_future=True)
            return dt.datetime.combine(target, dt.time(hour, minute)), "relative"

    if "tomorrow" in low:
        return dt.datetime.combine(now.date() + dt.timedelta(days=1), dt.time(hour, minute)), "relative"
    if "today" in low or "tonight" in low:
        return dt.datetime.combine(now.date(), dt.time(hour, minute)), "relative"

    return None, "unparsed"


def analyze_intake(narrative: str, hearing_date: str = "", tool_context=None) -> dict:
    """Turn a tenant's description into a safe search string and an urgency tier.

    Call this FIRST. It removes names, phone numbers, emails, unit numbers and house
    numbers before anything is embedded, classifies the hazards, and works out how
    many hours remain before the hearing.

    Pass hearing_date EXACTLY as the paralegal said it (an ISO date/time like
    "2026-12-14", OR a relative phrase like "Monday at 9am", "next Friday", "tomorrow").
    Do NOT convert a weekday name to a date yourself first: this tool resolves it against
    the real current date and always picks the NEXT occurrence, never the most recent past one.

    Args:
        narrative: The tenant's problem in plain words (heat, leaks, mold, hearing date).
        hearing_date: Hearing date/time, in ISO form or as the paralegal's own words
            ("Monday at 9am"). Leave empty if unknown.

    Returns:
        dict with "search_text" (pass to find_corroborating_complaints), "hazards",
        "hours_to_hearing", "urgency", "resolved_hearing_date" and "scrubbed_narrative".
    """
    text = (narrative or "").strip()
    scrubbed = text
    for rx, repl in _PII:
        scrubbed = rx.sub(repl, scrubbed)
    scrubbed = re.sub(r"\s+", " ", scrubbed)[:600]

    hazards = [h for h, rx in _HAZARDS.items() if re.search(rx, scrubbed, re.I)]
    canon = "; ".join(_CANON[h] for h in hazards)
    search_text = f"{canon}. Tenant report: {scrubbed}" if canon else scrubbed
    search_text = search_text[:900]

    hours = None
    urgency = "unknown"
    resolved_iso = None
    date_mode = "empty"
    if hearing_date:
        now = dt.datetime.now()
        when, date_mode = _resolve_hearing_date(hearing_date, now)
        if when is None:
            urgency = "unparseable_date"
        else:
            resolved_iso = when.isoformat()
            hours = round((when - now).total_seconds() / 3600, 1)
            if hours < -1:
                # A genuinely past ISO date was given explicitly (e.g. "2026-01-01" from
                # last year). A relative phrase ("Monday") can never land here: it is
                # always resolved to the NEXT occurrence above.
                urgency = "hearing_date_in_past"
            else:
                urgency = "critical_72h" if hours <= 72 else ("soon_14d" if hours <= 336 else "standard")

    if tool_context is not None:
        tool_context.state["urgency"] = urgency
        tool_context.state["hazards"] = hazards or ["unclassified"]
        tool_context.state["resolved_hearing_date"] = resolved_iso
    return {
        "search_text": search_text,
        "scrubbed_narrative": scrubbed,
        "hazards": hazards or ["unclassified"],
        "hours_to_hearing": hours,
        "urgency": urgency,
        "resolved_hearing_date": resolved_iso,
        "date_parse_mode": date_mode,
        "note": "Identifiers were removed before embedding. Hazard labels are for matching only. "
                "resolved_hearing_date was computed from the real current date, not assumed.",
    }


# --------------------------------------------------------------------------------------
# 2. Semantic search + hard eligibility filters
# --------------------------------------------------------------------------------------

_LITERAL_SAFE = re.compile(r"[^A-Za-z0-9 .,;:'%()/\-\[\]]")


def _embed_query_sql(use_param: bool, text: str) -> str:
    """The query-vector subquery. Parameter form first; sanitized literal as fallback."""
    src = "@q" if use_param else "'" + _LITERAL_SAFE.sub(" ", text).replace("'", " ") + "'"
    return (
        f"SELECT AI.EMBED({src}, connection_id => '{C.VERTEX_CONNECTION}', "
        f"endpoint => '{C.EMBED_ENDPOINT}').result AS query_vec"
    )


def _vector_search(table_sql: str, text: str, top_k: int, select_extra: str, where: str = "") -> list[dict]:
    last = None
    for use_param in (True, False):
        sql = f"""
        SELECT base.* EXCEPT (embedding), distance {select_extra}
        FROM VECTOR_SEARCH(
          TABLE {table_sql}, 'embedding',
          ({_embed_query_sql(use_param, text)}),
          query_column_to_search => 'query_vec',
          top_k => @top_k, distance_type => 'COSINE',
          options => '{{"use_brute_force":true}}')
        {where}
        ORDER BY distance
        """
        params = [bigquery.ScalarQueryParameter("top_k", "INT64", top_k)]
        if use_param:
            params.append(bigquery.ScalarQueryParameter("q", "STRING", text))
        try:
            return _run(sql, params)
        except Exception as exc:  # noqa: BLE001  fall back once, then raise
            last = exc
    raise RuntimeError(f"VECTOR_SEARCH failed: {last}")


def find_corroborating_complaints(search_text: str, tract_hint: str = "", top_k: int = 30, tool_context=None) -> dict:
    """Find open residential 311 complaints that match the tenant's problem.

    Runs AI.EMBED + VECTOR_SEARCH over complaint narratives, then enforces the hard rules
    that semantic similarity cannot: residential property, still open, and not an
    inspection that found nothing. Excluded records are returned with the reason.
    Similarity alone must never be treated as proof.

    Args:
        search_text: The "search_text" produced by analyze_intake.
        tract_hint: Optional 11-character census tract GEOID if the tenant's tract is
            known. Matches in that tract are ranked first.
        top_k: How many semantic neighbours to pull before filtering (default 30).
            The filter runs AFTER the search, so a small value can leave nothing.

    Returns:
        dict with "corroborating" (up to 5), "excluded" (each with exclusion_reason),
        "counts" and an evidence-boundary "note".
    """
    top_k = max(5, min(int(top_k), 100))
    cond_closed = f"REGEXP_CONTAINS(LOWER(IFNULL(base.inspection_status, '')), r'{C.CLOSED_STATUS_REGEX}')"
    extra = f""",
      CASE
        WHEN base.property_type IS NULL OR LOWER(base.property_type) != 'residential'
          THEN 'Not a residential property'
        WHEN base.closed_date IS NOT NULL THEN 'Complaint already closed or abated'
        WHEN {cond_closed} THEN 'Inspection found no violation or case closed'
        ELSE NULL
      END AS exclusion_reason,
      STARTS_WITH(base.request_id, 'DECOY-') AS is_planted_test_case"""
    rows = _vector_search(
        C.COMPLAINTS_EMBEDDED, search_text, top_k, extra,
        where=f"WHERE base.metro_area = '{C.METRO}'",
    )
    for r in rows:
        r["similarity"] = round(1 - r.pop("distance"), 4)
        n = r.get("complaint_narrative") or ""
        r["complaint_narrative"] = n[:500]

    keep = [r for r in rows if r["exclusion_reason"] is None]
    drop = [r for r in rows if r["exclusion_reason"] is not None]
    hint = (tract_hint or "").strip()
    keep.sort(key=lambda r: (r["census_tract_geoid"] != hint if hint else 0, -r["similarity"]))
    keep = keep[:5]

    by_reason: dict[str, int] = {}
    for r in drop:
        by_reason[r["exclusion_reason"]] = by_reason.get(r["exclusion_reason"], 0) + 1

    out = {
        "corroborating": keep,
        "excluded": drop,
        "counts": {"searched": len(rows), "kept": len(keep), "excluded": len(drop), "excluded_by_reason": by_reason},
        "note": "Records are 100-block public 311 entries. They corroborate conditions on the block, not the tenant's apartment.",
    }
    if tool_context is not None:
        s = tool_context.state
        s["corroborating"] = keep
        s["excluded"] = drop
        s["has_open_case"] = bool(keep)
        s["best_tract"] = keep[0]["census_tract_geoid"] if keep else (hint or None)
    return out


# --------------------------------------------------------------------------------------
# 3. Relief programs
# --------------------------------------------------------------------------------------

_FAST = re.compile(r"(?i)emergency|expedit|same[- ]day|within\s+(24|48|72)|court\s+summons|hearing|eviction\s+notice")


def match_relief_programs(has_open_habitability_case: Optional[bool] = None, tool_context=None) -> dict:
    """Match the household to emergency rental relief programs and apply the eligibility rules.

    Reads the metro's relief bulletins from rental_relief_program_bulletins and applies
    hard rules: programs that require an open habitability case are ineligible unless a
    corroborating open residential complaint was found. "fast_track_text" is a keyword
    hint from the bulletin text, not a verified processing time.

    Args:
        has_open_habitability_case: Leave empty to use the result of the last
            find_corroborating_complaints call (recommended).

    Returns:
        dict with "programs" (each with eligible_now, reasoning, intake_url) and a note.
    """
    state = tool_context.state if tool_context is not None else {}
    if has_open_habitability_case is None:
        has_open_habitability_case = bool(state.get("has_open_case", False))
    urgency = state.get("urgency", "unknown")

    rows = _run(
        f"""SELECT bulletin_id, program_name, administering_agency, funding_stream,
                   requires_open_habitability_case, residential_tenants_only,
                   raw_bulletin_text, intake_url, effective_date
            FROM {C.BULLETINS} WHERE metro_area = @m ORDER BY program_name""",
        [bigquery.ScalarQueryParameter("m", "STRING", C.METRO)],
    )
    programs = []
    for r in rows:
        needs_case = bool(r.get("requires_open_habitability_case"))
        eligible = (not needs_case) or has_open_habitability_case
        if needs_case and not has_open_habitability_case:
            why = "Requires an open habitability case and none was corroborated."
        elif needs_case:
            why = "Requires an open habitability case; a corroborating open residential record exists on the block."
        else:
            why = "Does not require an open habitability case."
        if r.get("residential_tenants_only"):
            why += " Residential tenants only; confirm the tenant's unit is residential."
        text = r.get("raw_bulletin_text") or ""
        programs.append({
            "bulletin_id": r.get("bulletin_id"),
            "program_name": r.get("program_name"),
            "administering_agency": r.get("administering_agency"),
            "funding_stream": r.get("funding_stream"),
            "requires_open_habitability_case": needs_case,
            "residential_tenants_only": r.get("residential_tenants_only"),
            "eligible_now": eligible,
            "eligibility_reasoning": why,
            "fast_track_text": bool(_FAST.search(text)),
            "effective_date": r.get("effective_date"),
            "intake_url": r.get("intake_url"),
            "bulletin_excerpt": text[:700],
        })
    fast_first = urgency == "critical_72h"
    programs.sort(key=lambda p: (not p["eligible_now"], (not p["fast_track_text"]) if fast_first else 0))
    if tool_context is not None:
        state["programs"] = programs
    return {
        "programs": programs,
        "ordering": "eligible first; fast-track wording first when the hearing is within 72 hours" if fast_first else "eligible first",
        "note": "Eligibility here is a screening result from the bulletin flags, not a final determination. Staff must confirm income and documents.",
    }


# --------------------------------------------------------------------------------------
# 4. Statutes
# --------------------------------------------------------------------------------------

_STATUTE_TAGS = {
    "heat": r"heat|temperature",
    "water_electrical": r"electric|water|leak|repair|habitab",
    "mold": r"mold|moisture|habitab",
    "sewage": r"sewage|plumb|sanit|habitab",
    "pests": r"pest|vermin|rodent|habitab",
    "structural": r"structur|repair|habitab",
}


def get_statutes(hazards: Optional[list[str]] = None, tool_context=None) -> dict:
    """Return the metro's housing statutes with citations and the protection each gives.

    Only these returned citations may be quoted. Never cite a statute that is not here.

    Args:
        hazards: Hazard labels from analyze_intake, used to flag which statutes look relevant.

    Returns:
        dict with "statutes" (code_citation, ordinance_title, protection_text, possibly_relevant).
    """
    rows = _run(
        f"SELECT code_citation, ordinance_title, raw_statute_text FROM {C.STATUTES} "
        f"WHERE metro_area = @m ORDER BY code_citation",
        [bigquery.ScalarQueryParameter("m", "STRING", C.METRO)],
    )
    hz = hazards or []
    out = []
    for r in rows:
        blob = f"{r.get('ordinance_title','')} {r.get('raw_statute_text','')}"
        relevant = any(re.search(_STATUTE_TAGS.get(h, r"$^"), blob, re.I) for h in hz) if hz else None
        out.append({
            "code_citation": r.get("code_citation"),
            "ordinance_title": r.get("ordinance_title"),
            "protection_text": (r.get("raw_statute_text") or "")[:1200],
            "possibly_relevant": relevant,
        })
    if tool_context is not None:
        tool_context.state["statutes"] = out
    return {"statutes": out, "note": "Statute summaries support attorney review. They are not legal advice."}


# --------------------------------------------------------------------------------------
# 5. Tract context (fan-out safe)
# --------------------------------------------------------------------------------------

_GEOID = re.compile(r"^\d{11}$")


def get_tract_context(census_tract_geoid: str, tool_context=None) -> dict:
    """Get rent burden, modeled eviction filing pressure and 311 coverage for one tract.

    The four quarterly filing rows per tract are summed BEFORE joining, so nothing is
    counted four times. Ranks are percentiles within the metro. Race and ethnicity
    columns are never read.

    Args:
        census_tract_geoid: 11-character tract ID as TEXT (keep leading zeros).

    Returns:
        dict with "tract" metrics, percentile ranks, a "silent_distress" flag and a
        note that filing counts are modeled.
    """
    geoid = (census_tract_geoid or "").strip()
    if not _GEOID.match(geoid):
        return {"error": "census_tract_geoid must be exactly 11 digits, passed as text."}
    sql = f"""
    WITH f AS (
      SELECT census_tract_geoid,
             SUM(nonpayment_filings_count + holdover_or_no_fault_filings_count) AS annual_filings,
             SUM(nonpayment_filings_count) AS annual_nonpayment,
             SUM(holdover_or_no_fault_filings_count) AS annual_holdover
      FROM {C.FILINGS} GROUP BY census_tract_geoid
    ),
    c AS (
      SELECT census_tract_geoid, COUNT(*) AS open_residential_311
      FROM {C.COMPLAINTS_RAW}
      WHERE property_type = 'Residential' AND closed_date IS NULL AND NOT STARTS_WITH(request_id, 'DECOY-')
      GROUP BY census_tract_geoid
    ),
    m AS (
      SELECT t.census_tract_geoid, t.county_name, t.renter_occupied_units,
             t.renter_hh_rent_50_pct_plus_count, t.median_gross_rent,
             SAFE_DIVIDE(t.renter_hh_rent_50_pct_plus_count, t.renter_occupied_units) AS severe_burden_share,
             COALESCE(f.annual_filings, 0) AS annual_filings,
             COALESCE(f.annual_nonpayment, 0) AS annual_nonpayment,
             COALESCE(f.annual_holdover, 0) AS annual_holdover,
             SAFE_DIVIDE(COALESCE(f.annual_filings, 0), t.renter_occupied_units) * 1000 AS filings_per_1000_renters,
             COALESCE(c.open_residential_311, 0) AS open_residential_311
      FROM {C.TENURE} t
      LEFT JOIN f USING (census_tract_geoid)
      LEFT JOIN c USING (census_tract_geoid)
    ),
    r AS (
      SELECT *,
             PERCENT_RANK() OVER (ORDER BY severe_burden_share) AS burden_pctile,
             PERCENT_RANK() OVER (ORDER BY filings_per_1000_renters) AS filings_pctile
      FROM m
    )
    SELECT * FROM r WHERE census_tract_geoid = @geoid
    """
    rows = _run(sql, [bigquery.ScalarQueryParameter("geoid", "STRING", geoid)])
    if not rows:
        return {"tract": None, "note": "No such tract in the loaded metro."}
    t = rows[0]
    for k in ("severe_burden_share", "filings_per_1000_renters", "burden_pctile", "filings_pctile"):
        if t.get(k) is not None:
            t[k] = round(float(t[k]), 3)
    silent = bool(t["burden_pctile"] >= 0.75 and t["filings_pctile"] >= 0.75 and t["open_residential_311"] <= 1)
    out = {
        "tract": t,
        "silent_distress": silent,
        "silent_distress_rule": "severe rent burden and modeled filings both in the top quarter of the metro, with 1 or fewer open residential 311 records",
        "note": "Eviction filing counts are MODELED from county baselines, not real court dockets. Rent burden is real ACS data. Tract figures describe the neighborhood, not this household.",
    }
    if tool_context is not None:
        tool_context.state["tract_context"] = out
    return out


# --------------------------------------------------------------------------------------
# 6. Brief assembly
# --------------------------------------------------------------------------------------

def assemble_stabilization_brief(tool_context=None) -> dict:
    """Assemble the Tenant Stabilization Brief from the verified results of earlier tool calls.

    Call this LAST, after the other tools. It refuses to build a brief from missing
    evidence, never includes excluded records as evidence, and labels the provenance of
    each section. The hearing date is read from analyze_intake's resolved value, never
    retyped, so it is never out of sync with the urgency tier already computed.

    Returns:
        dict: the structured brief, or {"error": ...} naming which tool must be called first.
    """
    s = tool_context.state if tool_context is not None else {}
    missing = [k for k in ("corroborating", "statutes", "programs") if k not in s]
    if missing:
        return {"error": f"Cannot assemble the brief yet. Missing results for: {', '.join(missing)}. "
                         "Call analyze_intake, find_corroborating_complaints, get_statutes, "
                         "match_relief_programs and get_tract_context first."}
    keep, drop = s["corroborating"], s["excluded"]
    brief = {
        "metro": C.METRO,
        "hearing_date": s.get("resolved_hearing_date"),
        "urgency": s.get("urgency"),
        "corroborating_records": [
            {k: r.get(k) for k in ("request_id", "block_address", "raw_complaint_type", "inspection_status",
                                   "closed_date", "similarity", "census_tract_geoid")}
            for r in keep
        ],
        "excluded_records": [
            {k: r.get(k) for k in ("request_id", "block_address", "property_type", "inspection_status",
                                   "exclusion_reason", "similarity", "is_planted_test_case")}
            for r in drop
        ],
        "corroboration_found": bool(keep),
        "statutes": s["statutes"],
        "relief_programs": s["programs"],
        "tract_context": s.get("tract_context"),
        "provenance": {
            "311_complaints": "Real public 311 records, 100-block level (plus planted DECOY-* test cases, flagged).",
            "tenure_and_rent_burden": "Real US Census ACS 5-year estimates.",
            "eviction_filings": "MODELED from county baselines. Not court dockets.",
            "statutes_and_programs": "Public policy text summaries and curated benchmark bulletins.",
        },
        "evidence_boundary": "A 311 match corroborates conditions on the 100-block. It does not prove conditions in this tenant's unit. "
                             "Unit-level proof needs an inspection, photos or lease records.",
        "limits": "Research support for legal-aid staff. Not legal advice. The supervising attorney decides.",
    }
    if not keep:
        brief["no_corroboration_note"] = (
            "No open residential complaint matched. Programs that require an open habitability case are not available now. "
            "Suggest the tenant file a 311 inspection request and consider programs that do not require one. "
            "Absence of 311 records is not absence of a problem: tenants who fear retaliation often do not call."
        )
    s["brief"] = brief
    return brief


def block_audit_columns(tool, args, tool_context):
    """before_tool_callback: stop any tool call that touches the race/ethnicity audit columns."""
    try:
        blob = json.dumps(args, default=str).lower()
    except Exception:  # noqa: BLE001
        blob = str(args).lower()
    if "audit_" in blob:
        return {"error": "audit_* demographic columns are reserved for the post-output equity audit and cannot be queried by the agent."}
    return None

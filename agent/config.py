"""Central settings. Everything is overridable by environment variable; no secrets live here."""

import os

PROJECT = os.environ.get("GOOGLE_CLOUD_PROJECT", "qwiklabs-gcp-00-1ee9f5460461")
DATASET = os.environ.get("BQ_DATASET", "a4i_housing")
BQ_LOCATION = os.environ.get("BQ_LOCATION", "US")  # must match the dataset and the Vertex connection
METRO = os.environ.get("A4I_METRO", "New York")
MODEL = os.environ.get("AGENT_MODEL", "gemini-2.5-flash")

VERTEX_CONNECTION = os.environ.get("VERTEX_CONNECTION", "us.a4i-vertex")
EMBED_ENDPOINT = os.environ.get("EMBED_ENDPOINT", "gemini-embedding-2")

BQ_MCP_URL = os.environ.get("BQ_MCP_URL", "https://bigquery.googleapis.com/mcp")


def table(name: str) -> str:
    return f"`{PROJECT}.{DATASET}.{name}`"


COMPLAINTS_EMBEDDED = table("complaints_embedded")  # built by notebook Section 13, Step B
BULLETINS = table("rental_relief_program_bulletins")
STATUTES = table("municipal_housing_ordinance_statutes")
TENURE = table("acs_tract_housing_tenure")
FILINGS = table("court_eviction_filings")
COMPLAINTS_RAW = table("municipal_311_housing_complaints")

# Inspection outcomes that mean "nothing actionable is open". Matched case-insensitively.
# The starter data uses 'Closed - Abated' and 'Closed - No Violation'; confirm with sql/02_verify.sql.
CLOSED_STATUS_REGEX = r"^closed|no violation|abated|unfounded|unsubstantiated"

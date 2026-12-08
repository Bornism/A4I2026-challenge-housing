"""Google-managed BigQuery MCP server, consumed through ADK's McpToolset.

We do not author the server. Google hosts it; we authenticate with the runtime service
account (Application Default Credentials). The agent uses it only for read-only inspection
and follow-up data questions, never as the evidence search.
"""

import inspect

import google.auth
from google.adk.tools.mcp_tool.mcp_session_manager import StreamableHTTPConnectionParams
from google.adk.tools.mcp_tool.mcp_toolset import McpToolset
from google.auth.transport.requests import Request

from . import config as C

SCOPES = ["https://www.googleapis.com/auth/bigquery"]

# Read-only tools. Confirm the names with the server's tools/list on first run: a filter that
# names a tool the server does not have silently exposes nothing.
ALLOWED_MCP_TOOLS = [
    "list_dataset_ids", "list_table_ids", "get_dataset_info", "get_table_info",
    "execute_sql_readonly",  # the only read-only SQL tool; plain execute_sql can mutate, so it is excluded
]

_creds, _ = google.auth.default(scopes=SCOPES)


def _auth_headers(_context=None) -> dict:
    """Fresh bearer token per call; access tokens expire after about an hour."""
    if not _creds.valid:
        _creds.refresh(Request())
    return {"Authorization": f"Bearer {_creds.token}", "x-goog-user-project": C.PROJECT}


_kwargs = {}
if "header_provider" in inspect.signature(McpToolset.__init__).parameters:
    _conn = StreamableHTTPConnectionParams(url=C.BQ_MCP_URL)
    _kwargs["header_provider"] = _auth_headers
else:
    # Older ADK: static headers, so the token is fixed at startup. Upgrade google-adk for
    # long-lived instances.
    _conn = StreamableHTTPConnectionParams(url=C.BQ_MCP_URL, headers=_auth_headers())

bigquery_mcp_toolset = McpToolset(connection_params=_conn, tool_filter=ALLOWED_MCP_TOOLS, **_kwargs)

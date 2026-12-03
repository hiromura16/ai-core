"""Read-only MCP tools for the lab data, served over standard input and output."""

from contextlib import contextmanager
from typing import Annotated

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from lab.audit import audit
from lab.warehouse import inspection_summary, search_inspections


server = MCPServer("Foundation AI Lab")
read_only = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)
Site = Annotated[str, Field(min_length=1, max_length=32)]


@contextmanager
def scoped_audit(operation: str, site: str):
    try:
        with audit(operation) as event:
            if site not in {"east", "west"}:
                raise PermissionError("This tool can only read the east and west synthetic sites.")
            yield event
    except PermissionError as error:
        raise ToolError(str(error)) from None


@server.tool(annotations=read_only)
def summarize_inspections(site: Site) -> dict:
    """Summarize the number and inspection intervals of synthetic equipment at one site."""
    with scoped_audit("mcp.summary", site) as event:
        result = inspection_summary(site)
        event["rows_returned"] = result["equipment_count"]
        return result


@server.tool(annotations=read_only)
def find_inspections(
    site: Site,
    query: Annotated[str, Field(min_length=1, max_length=256)],
    limit: Annotated[int, Field(ge=1, le=10)] = 3,
) -> list[dict]:
    """Find matching synthetic inspections at one site and return their source IDs."""
    with scoped_audit("mcp.search", site) as event:
        results = search_inspections(site, query, limit)
        event["rows_returned"] = len(results)
        return results


if __name__ == "__main__":
    server.run(transport="stdio")

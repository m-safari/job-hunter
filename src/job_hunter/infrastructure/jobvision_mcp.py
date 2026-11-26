"""Small stdio client for the read-only Jobvision MCP server."""

from __future__ import annotations

import json
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class JobVisionMCPError(RuntimeError):
    """Raised when the Jobvision MCP server cannot return search results."""


class JobVisionMCPClient:
    async def search_jobs(
        self, keyword: str, city: str | None = None, limit: int = 10
    ) -> dict[str, Any]:
        arguments: dict[str, Any] = {
            "keyword": keyword,
            "sort": "newest",
            "limit": limit,
        }
        if city:
            arguments["city"] = city

        server = StdioServerParameters(command="uvx", args=["jobvision-mcp"])
        try:
            async with stdio_client(server) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    result = await session.call_tool("jv_search", arguments=arguments)
        except Exception as exc:
            raise JobVisionMCPError(f"Could not connect to Jobvision MCP: {exc}") from exc

        if getattr(result, "isError", False):
            message = "; ".join(
                content.text
                for content in result.content
                if getattr(content, "type", None) == "text"
            )
            raise JobVisionMCPError(message or "Jobvision MCP search failed.")

        for content in result.content:
            if getattr(content, "type", None) == "text":
                try:
                    data = json.loads(content.text)
                except json.JSONDecodeError as exc:
                    raise JobVisionMCPError("Jobvision MCP returned invalid JSON.") from exc
                if isinstance(data, dict):
                    return data

        raise JobVisionMCPError("Jobvision MCP returned no job results.")

"""stdio client for searching Jobvision and fetching full job details."""

from __future__ import annotations

import json
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class JobVisionMCPError(RuntimeError):
    """Raised when the Jobvision MCP server cannot return search results."""


class JobVisionMCPClient:
    async def search_jobs(
        self, keyword: str, city: str | None = None, limit: int = 200
    ) -> dict[str, Any]:
        if not 1 <= limit <= 200:
            raise ValueError("limit must be between 1 and 200")

        arguments: dict[str, Any] = {"keyword": keyword, "sort": "newest"}
        if city:
            arguments["city"] = city

        server = StdioServerParameters(command="uvx", args=["jobvision-mcp"])
        try:
            async with stdio_client(server) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    cards, total, pages = await self._search_pages(
                        session, arguments, limit
                    )
                    jobs = []
                    for card in cards:
                        jobs.append(
                            await self._call_tool(
                                session, "jv_job", {"job_id": int(card["id"])}
                            )
                        )
        except JobVisionMCPError:
            raise
        except Exception as exc:
            raise JobVisionMCPError(f"Jobvision MCP request failed: {exc}") from exc

        return {"total": total, "pages": pages, "fetched": len(jobs), "jobs": jobs}

    async def _search_pages(
        self, session: ClientSession, arguments: dict[str, Any], limit: int
    ) -> tuple[list[dict[str, Any]], int, int]:
        cards: list[dict[str, Any]] = []
        seen_ids: set[Any] = set()
        total = 0
        pages = 0

        while len(cards) < limit:
            page = pages + 1
            page_limit = min(30, limit - len(cards))
            result = await self._call_tool(
                session,
                "jv_search",
                {**arguments, "page": page, "limit": page_limit},
            )
            page_jobs = result.get("jobs", [])
            if not isinstance(page_jobs, list):
                raise JobVisionMCPError("Jobvision MCP returned an invalid jobs list.")

            total = int(result.get("total", 0))
            pages = page
            for card in page_jobs:
                if not isinstance(card, dict) or "id" not in card:
                    raise JobVisionMCPError("Jobvision MCP returned a job without an id.")
                if card["id"] not in seen_ids:
                    seen_ids.add(card["id"])
                    cards.append(card)

            if (
                not page_jobs
                or len(page_jobs) < page_limit
                or len(cards) >= limit
                or page * 30 >= total
            ):
                break

        return cards[:limit], total, pages

    @staticmethod
    async def _call_tool(
        session: ClientSession, name: str, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        result = await session.call_tool(name, arguments=arguments)
        if getattr(result, "isError", False):
            message = "; ".join(
                content.text
                for content in result.content
                if getattr(content, "type", None) == "text"
            )
            raise JobVisionMCPError(message or f"Jobvision MCP tool {name!r} failed.")

        for content in result.content:
            if getattr(content, "type", None) == "text":
                try:
                    data = json.loads(content.text)
                except json.JSONDecodeError as exc:
                    raise JobVisionMCPError("Jobvision MCP returned invalid JSON.") from exc
                if isinstance(data, dict):
                    return data

        raise JobVisionMCPError(f"Jobvision MCP tool {name!r} returned no data.")

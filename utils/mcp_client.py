"""
MCP client for calling tools on the MCP server.
"""

import asyncio
from typing import Any

from fastmcp import Client
from loguru import logger


class MCPToolClient:
    """Client for interacting with MCP server tools."""

    def __init__(self, server_url: str):
        """
        Initialize MCP client.

        Args:
            server_url: MCP server URL (e.g., "http://localhost:8008/sse")
        """
        self.server_url = server_url
        self._tools_cache: list[dict] | None = None

    async def _get_client(self) -> Client:
        """Create a new client connection."""
        return Client(self.server_url)

    async def list_tools_async(self) -> list[dict]:
        """List available tools from MCP server."""
        async with await self._get_client() as client:
            tools = await client.list_tools()
            result = []
            for tool in tools:
                tool_def = {
                    "type": "function",
                    "function": {
                        "name": tool.name,
                        "description": tool.description or "",
                        "parameters": tool.inputSchema or {"type": "object", "properties": {}},
                    },
                }
                result.append(tool_def)
            return result

    async def call_tool_async(self, name: str, arguments: dict) -> str:
        """
        Call a tool on the MCP server.

        Args:
            name: Tool name
            arguments: Tool arguments

        Returns:
            Tool result as string
        """
        async with await self._get_client() as client:
            logger.info(f"Calling tool: {name}({arguments})")
            result = await client.call_tool(name, arguments)

            # Extract text content from CallToolResult
            text_parts = []
            # result.content is a list of ContentBlock
            if hasattr(result, "content"):
                for content in result.content:
                    if hasattr(content, "text"):
                        text_parts.append(content.text)
                    elif hasattr(content, "data"):
                        text_parts.append(f"[binary data]")
                    else:
                        text_parts.append(str(content))
            else:
                text_parts.append(str(result))

            result_text = "\n".join(text_parts) if text_parts else "OK"
            logger.info(f"Tool result: {result_text}")
            return result_text

    def list_tools(self) -> list[dict]:
        """List available tools (sync wrapper)."""
        return asyncio.run(self.list_tools_async())

    def call_tool(self, name: str, arguments: dict) -> str:
        """Call a tool (sync wrapper)."""
        return asyncio.run(self.call_tool_async(name, arguments))

    def get_tools_for_llm(self) -> list[dict]:
        """
        Get tools in OpenAI function calling format.
        Uses cached tools if available.
        """
        if self._tools_cache is None:
            self._tools_cache = self.list_tools()
        return self._tools_cache

    def refresh_tools(self):
        """Refresh the tools cache."""
        self._tools_cache = None


def create_mcp_client(server_url: str) -> MCPToolClient:
    """Create an MCP client from server URL."""
    # Ensure URL ends with /sse for SSE transport
    if not server_url.endswith("/sse"):
        server_url = server_url.rstrip("/") + "/sse"
    return MCPToolClient(server_url)

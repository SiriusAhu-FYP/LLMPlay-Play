"""
MCP client for calling tools on the MCP server.

Following FastMCP best practices:
- Use async/await properly with shared event loop
- Cache tool definitions for efficiency
- Handle connection errors gracefully
"""

import asyncio
from typing import Any

from fastmcp import Client
from loguru import logger


class MCPToolClient:
    """
    Client for interacting with MCP server tools.
    
    Uses FastMCP's Client with proper async handling and connection management.
    """

    def __init__(self, server_url: str):
        """
        Initialize MCP client.

        Args:
            server_url: MCP server URL (e.g., "http://localhost:8008/sse")
        """
        self.server_url = server_url
        self._tools_cache: list[dict] | None = None
        self._loop: asyncio.AbstractEventLoop | None = None

    def _get_or_create_loop(self) -> asyncio.AbstractEventLoop:
        """Get existing event loop or create a new one."""
        try:
            loop = asyncio.get_running_loop()
            return loop
        except RuntimeError:
            # No running loop, create one
            if self._loop is None or self._loop.is_closed():
                self._loop = asyncio.new_event_loop()
                asyncio.set_event_loop(self._loop)
            return self._loop

    def _run_async(self, coro):
        """Run async coroutine in sync context."""
        try:
            # Check if there's already a running loop
            loop = asyncio.get_running_loop()
            # If we're already in an async context, we can't use run()
            # This shouldn't happen in our use case, but handle it gracefully
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(asyncio.run, coro)
                return future.result()
        except RuntimeError:
            # No running loop, safe to use asyncio.run()
            return asyncio.run(coro)

    async def list_tools_async(self) -> list[dict]:
        """
        List available tools from MCP server.
        
        Returns tools in OpenAI function calling format.
        """
        async with Client(self.server_url) as client:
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
            Tool result as string (JSON or text)
        """
        async with Client(self.server_url) as client:
            logger.info(f"Calling tool: {name}({arguments})")
            result = await client.call_tool(name, arguments)

            # Extract text content from CallToolResult
            text_parts = []
            if hasattr(result, "content"):
                for content in result.content:
                    if hasattr(content, "text"):
                        text_parts.append(content.text)
                    elif hasattr(content, "data"):
                        text_parts.append("[binary data]")
                    else:
                        text_parts.append(str(content))
            else:
                text_parts.append(str(result))

            result_text = "\n".join(text_parts) if text_parts else "OK"
            logger.info(f"Tool result: {result_text}")
            return result_text

    def list_tools(self) -> list[dict]:
        """List available tools (sync wrapper)."""
        return self._run_async(self.list_tools_async())

    def call_tool(self, name: str, arguments: dict) -> str:
        """Call a tool (sync wrapper)."""
        return self._run_async(self.call_tool_async(name, arguments))

    def get_tools_for_llm(self) -> list[dict]:
        """
        Get tools in OpenAI function calling format.
        
        Uses cached tools if available for better performance.
        """
        if self._tools_cache is None:
            self._tools_cache = self.list_tools()
        return self._tools_cache

    def refresh_tools(self) -> list[dict]:
        """Refresh the tools cache and return updated tools."""
        self._tools_cache = None
        return self.get_tools_for_llm()


def create_mcp_client(server_url: str) -> MCPToolClient:
    """
    Create an MCP client from server URL.
    
    Args:
        server_url: Base server URL (e.g., "http://localhost:8008")
                   The /sse endpoint will be appended automatically.
    
    Returns:
        Configured MCPToolClient instance
    """
    # Ensure URL ends with /sse for SSE transport
    if not server_url.endswith("/sse"):
        server_url = server_url.rstrip("/") + "/sse"
    return MCPToolClient(server_url)

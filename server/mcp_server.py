"""
MCP Server entry point.
Exposes game-specific tools following FastMCP best practices.
"""

import sys
import tomllib
from pathlib import Path

from fastmcp import FastMCP
from loguru import logger


def load_config() -> dict:
    """Load configuration from config.toml."""
    config_path = Path(__file__).parent.parent / "config.toml"
    if not config_path.exists():
        logger.error(f"Config file not found: {config_path}")
        sys.exit(1)
    
    with open(config_path, "rb") as f:
        return tomllib.load(f)


def create_server(game_name: str | None = None) -> FastMCP:
    """
    Create MCP server with game-specific tools.
    
    Following FastMCP best practices:
    - Use mcp.tool() to register existing functions directly
    - Avoid re-defining wrapper functions
    - Keep tool definitions clean and focused
    """
    if game_name is None:
        config = load_config()
        game_name = config.get("game", {}).get("name", "2048")
    
    mcp = FastMCP(name=f"LLMPlay-{game_name}")
    
    # Register global victory tool
    @mcp.tool(description="Call when game/level is completed successfully.")
    def game_victory() -> dict:
        """Signal that the game or level has been won."""
        return {"status": "victory", "message": "Game completed!"}
    
    # Register game-specific tools
    game_name_lower = game_name.lower()
    
    if game_name_lower == "2048":
        from server.games.game_2048.tools import make_moves
        # Register the function directly with custom description
        mcp.tool(
            description="Execute multiple moves at once. Pass 3-8 directions like ['down','left','down','left']. Valid moves: up, down, left, right."
        )(make_moves)
        logger.info("Registered 2048 game tools: make_moves, game_victory")
    
    elif game_name_lower == "sokoban":
        from server.games.sokoban.tools import make_moves
        # Register the function directly with custom description
        mcp.tool(
            description="Execute multiple moves at once. Pass 3-8 directions like ['up','right','down','left']. Valid moves: up, down, left, right."
        )(make_moves)
        logger.info("Registered sokoban game tools: make_moves, game_victory")
    
    else:
        logger.warning(f"Unknown game: {game_name}, only game_victory tool registered")
    
    return mcp


def main():
    """Main entry point for MCP server."""
    config = load_config()
    game_name = config.get("game", {}).get("name", "2048")
    mcp_config = config.get("mcp", {})
    
    server_url = mcp_config.get("server_url", "http://localhost:8008")
    port = 8008
    if ":" in server_url.split("//")[-1]:
        port = int(server_url.split(":")[-1].rstrip("/"))
    
    logger.info(f"Starting MCP server for game: {game_name}")
    logger.info(f"Server URL: {server_url}")
    
    mcp = create_server(game_name)
    mcp.run(transport="sse", host="127.0.0.1", port=port)


if __name__ == "__main__":
    main()

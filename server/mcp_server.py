"""
MCP Server entry point.
Exposes game-specific tools only.
"""

import sys
import tomllib
from pathlib import Path
from fastmcp import FastMCP
from loguru import logger

from server.games.game_2048 import tools as game_2048_tools
from server.games.sokoban import tools as sokoban_tools


def load_config() -> dict:
    """Load configuration from config.toml."""
    config_path = Path(__file__).parent.parent / "config.toml"
    if not config_path.exists():
        logger.error(f"Config file not found: {config_path}")
        sys.exit(1)
    
    with open(config_path, "rb") as f:
        return tomllib.load(f)


def create_server(game_name: str | None = None) -> FastMCP:
    """Create MCP server with game-specific tools only."""
    if game_name is None:
        config = load_config()
        game_name = config.get("game", {}).get("name", "2048")
    
    mcp = FastMCP(name=f"LLMPlay-{game_name}")
    
    # Victory tool for all games
    @mcp.tool
    def game_victory() -> dict:
        """Call when game/level is completed."""
        return {"status": "victory", "message": "Game completed!"}
    
    # Game-specific tools
    if game_name.lower() == "2048":
        @mcp.tool
        def make_moves(moves: list[str]) -> dict:
            """Execute sequence: up/down/left/right."""
            return game_2048_tools.make_moves(moves)
        
        logger.info("Registered 2048 game tools")
    
    elif game_name.lower() == "sokoban":
        @mcp.tool
        def make_moves(moves: list[str]) -> dict:
            """Execute sequence: up/down/left/right."""
            return sokoban_tools.make_moves(moves)
        
        logger.info("Registered sokoban game tools")
    
    else:
        logger.warning(f"Unknown game: {game_name}, no tools registered")
    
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

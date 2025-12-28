"""
MCP Server entry point.
Exposes game-specific tools based on config.
"""

import sys
import tomllib
from pathlib import Path
from fastmcp import FastMCP
from loguru import logger

# Import general tools
from server.general_tools import (
    press_key,
    press_keys,
    hold_key,
    mouse_click,
    mouse_move,
    wait,
)

# Import game-specific tools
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
    """
    Create MCP server with tools for the specified game.
    
    Args:
        game_name: Game name (e.g., '2048', 'sokoban'). If None, load from config.
        
    Returns:
        Configured FastMCP server
    """
    if game_name is None:
        config = load_config()
        game_name = config.get("game", {}).get("name", "2048")
    
    mcp = FastMCP(name=f"LLMPlay-{game_name}")
    
    # Register general tools
    @mcp.tool
    def key_press(key: str) -> str:
        """Press a key."""
        return press_key(key)
    
    @mcp.tool
    def key_sequence(keys: list[str], delay: float = 0.05) -> str:
        """Press multiple keys in sequence."""
        return press_keys(keys, delay)
    
    @mcp.tool
    def key_hold(key: str, duration: float = 0.1) -> str:
        """Hold a key for a duration."""
        return hold_key(key, duration)
    
    @mcp.tool
    def click(x: int, y: int, button: str = "left") -> str:
        """Click mouse at position."""
        return mouse_click(x, y, button)
    
    @mcp.tool
    def move_mouse(x: int, y: int) -> str:
        """Move mouse to position."""
        return mouse_move(x, y)
    
    @mcp.tool
    def pause(seconds: float) -> str:
        """Wait for specified duration."""
        return wait(seconds)
    
    # Register game_victory for all games
    @mcp.tool
    def game_victory() -> dict:
        """
        Declare game victory. Call this when the game/level is completed.
        This will end the current game session.
        
        Returns:
            Victory status
        """
        return {"status": "victory", "message": "Game completed!"}
    
    # Register game-specific tools
    if game_name.lower() == "2048":
        @mcp.tool
        def execute_moves(moves: list[str]) -> dict:
            """
            Execute a sequence of moves in order.
            Plan multiple moves ahead and execute them all at once.
            
            Args:
                moves: List of directions, e.g. ["left", "left", "down", "left"]
                       Valid directions: "up", "down", "left", "right"
            
            Returns:
                Execution result with count of moves executed
            """
            return game_2048_tools.execute_sequence(moves)
        
        logger.info("Registered 2048 game tools")
    
    elif game_name.lower() == "sokoban":
        @mcp.tool
        def execute_moves(moves: list[str]) -> dict:
            """
            Execute a sequence of moves in order.
            Plan your moves and execute them all at once.
            
            Args:
                moves: List of directions, e.g. ["up", "right", "right", "down"]
                       Valid directions: "up", "down", "left", "right"
            
            Returns:
                Execution result with count of moves executed
            """
            return sokoban_tools.execute_sequence(moves)
        
        @mcp.tool
        def reset_level() -> str:
            """Reset current level if stuck."""
            return sokoban_tools.reset_level()
        
        logger.info("Registered sokoban game tools")
    
    else:
        logger.warning(f"Unknown game: {game_name}, using general tools only")
    
    return mcp


def main():
    """Main entry point for MCP server."""
    config = load_config()
    game_name = config.get("game", {}).get("name", "2048")
    mcp_config = config.get("mcp", {})
    
    # Parse server URL for host/port
    server_url = mcp_config.get("server_url", "http://localhost:8008")
    # Extract port from URL
    port = 8008
    if ":" in server_url.split("//")[-1]:
        port = int(server_url.split(":")[-1].rstrip("/"))
    
    logger.info(f"Starting MCP server for game: {game_name}")
    logger.info(f"Server URL: {server_url}")
    
    mcp = create_server(game_name)
    mcp.run(transport="sse", host="127.0.0.1", port=port)


if __name__ == "__main__":
    main()

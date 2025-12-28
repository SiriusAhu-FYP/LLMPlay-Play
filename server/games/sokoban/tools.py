"""
Sokoban game specific MCP tools.

These tools are designed to be registered with FastMCP's mcp.tool() decorator.
Each function has proper type hints for automatic schema generation.
"""

import time
import tomllib
from pathlib import Path

from server.general_tools import press_key


def get_move_delay() -> float:
    """Get move delay from config.toml, default 100ms."""
    try:
        config_path = Path(__file__).parent.parent.parent.parent / "config.toml"
        if config_path.exists():
            with open(config_path, "rb") as f:
                config = tomllib.load(f)
            delay_ms = config.get("gameplay", {}).get("move_delay_ms", 100)
            return delay_ms / 1000.0
    except Exception:
        pass
    return 0.1


def make_moves(moves: list[str]) -> dict:
    """
    Execute a sequence of moves in Sokoban.
    
    Args:
        moves: List of directions to execute. Valid values: "up", "down", "left", "right".
               Recommended to pass 3-8 moves at once for efficiency.
    
    Returns:
        Dictionary with execution results:
        - executed: Number of moves successfully executed
        - total: Total number of moves requested
        - results: List of result strings for each move
    """
    valid = {"up", "down", "left", "right"}
    delay = get_move_delay()
    results = []
    executed = 0

    for move in moves:
        m = move.lower().strip()
        if m in valid:
            press_key(m)
            results.append(f"{m}: OK")
            executed += 1
            time.sleep(delay)
        else:
            results.append(f"{move}: INVALID")

    return {"executed": executed, "total": len(moves), "results": results}

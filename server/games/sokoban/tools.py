"""
Sokoban game specific MCP tools.
Uses arrow keys to move the player.
Supports action sequences for multi-step planning.
"""

import tomllib
import time
from pathlib import Path
from server.general_tools import press_key


def get_move_delay() -> float:
    """Get move delay from config.toml, default 100ms."""
    try:
        config_path = Path(__file__).parent.parent.parent / "config.toml"
        if config_path.exists():
            with open(config_path, "rb") as f:
                config = tomllib.load(f)
            delay_ms = config.get("gameplay", {}).get("move_delay_ms", 100)
            return delay_ms / 1000.0  # Convert ms to seconds
    except Exception:
        pass
    return 0.1  # Default 100ms


def reset_level() -> str:
    """Reset current level (press R)."""
    return press_key("r")


def execute_sequence(moves: list[str]) -> dict:
    """
    Execute a sequence of moves.

    Args:
        moves: List of move directions ('up', 'down', 'left', 'right')

    Returns:
        dict with executed_count and results
    """
    valid_moves = {"up", "down", "left", "right"}
    delay = get_move_delay()
    results = []
    executed = 0

    for move in moves:
        move_lower = move.lower().strip()
        if move_lower in valid_moves:
            press_key(move_lower)
            results.append(f"{move_lower}: OK")
            executed += 1
            time.sleep(delay)
        else:
            results.append(f"{move}: INVALID")

    return {
        "executed_count": executed,
        "total_requested": len(moves),
        "results": results,
    }


def game_victory() -> dict:
    """
    Declare game victory. Call when all boxes are on targets.

    Returns:
        dict indicating victory status
    """
    return {
        "status": "victory",
        "message": "Level completed successfully!",
    }


def get_tools() -> list[callable]:
    """Return list of sokoban game tools."""
    return [execute_sequence, reset_level, game_victory]

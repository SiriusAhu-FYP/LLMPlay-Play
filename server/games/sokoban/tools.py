"""
Sokoban game specific MCP tools.
Uses arrow keys to move the player.
Supports action sequences for multi-step planning.
"""

import time
from server.general_tools import press_key

# Action delay between sequence steps
SEQUENCE_DELAY = 0.15


def move_up() -> str:
    """Move player up."""
    return press_key("up")


def move_down() -> str:
    """Move player down."""
    return press_key("down")


def move_left() -> str:
    """Move player left."""
    return press_key("left")


def move_right() -> str:
    """Move player right."""
    return press_key("right")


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
    results = []
    executed = 0
    
    for move in moves:
        move_lower = move.lower().strip()
        if move_lower in valid_moves:
            press_key(move_lower)
            results.append(f"{move_lower}: OK")
            executed += 1
            time.sleep(SEQUENCE_DELAY)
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
    return [move_up, move_down, move_left, move_right, reset_level, execute_sequence, game_victory]

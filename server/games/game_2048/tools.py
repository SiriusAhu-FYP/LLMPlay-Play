"""
2048 game specific MCP tools.
Uses arrow keys to control the game.
Supports both single moves and action sequences.
"""

import time
from server.general_tools import press_key

# Action delay between sequence steps
SEQUENCE_DELAY = 0.1


def move_up() -> str:
    """Move tiles up."""
    return press_key("up")


def move_down() -> str:
    """Move tiles down."""
    return press_key("down")


def move_left() -> str:
    """Move tiles left."""
    return press_key("left")


def move_right() -> str:
    """Move tiles right."""
    return press_key("right")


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


def get_tools() -> list[callable]:
    """Return list of 2048 game tools."""
    return [move_up, move_down, move_left, move_right, execute_sequence]

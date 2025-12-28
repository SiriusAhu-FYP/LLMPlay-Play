"""
Sokoban game specific MCP tools.
Uses arrow keys to move the player.
"""

from server.general_tools import press_key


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


def get_tools() -> list[callable]:
    """Return list of sokoban game tools."""
    return [move_up, move_down, move_left, move_right, reset_level]

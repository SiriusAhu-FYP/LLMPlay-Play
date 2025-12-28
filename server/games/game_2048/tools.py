"""
2048 game specific MCP tools.
Uses arrow keys to control the game.
"""

from server.general_tools import press_key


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


def get_tools() -> list[callable]:
    """Return list of 2048 game tools."""
    return [move_up, move_down, move_left, move_right]

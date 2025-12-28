"""
Sokoban game specific MCP tools.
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
            return delay_ms / 1000.0
    except Exception:
        pass
    return 0.1


def make_moves(moves: list[str]) -> dict:
    """Execute sequence: up/down/left/right."""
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


def game_victory() -> dict:
    """Declare level completed."""
    return {"status": "victory", "message": "Level completed!"}


def get_tools() -> list:
    """Return list of sokoban game tools."""
    return [make_moves, game_victory]

"""
Test multiple VLM models playing Sokoban with REAL game interactions.

Prerequisites:
- Sokoban game open in browser
- MCP server running: uv run python server/mcp_server.py
- Window title configured (pass as argument or set game.window_title in config.toml)

Results saved to tests/results/sokoban/XXXX_timestamp.csv

Usage:
    uv run python tests/test_models_sokoban.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from tests.games.sokoban import GAME_NAME, TOOLS, SYSTEM_PROMPT, GAME_PROMPT
from tests.runner import run_game_test


if __name__ == "__main__":
    # You can specify a custom window title here if different from config
    # window_title = "Sokoban - Mozilla Firefox"
    run_game_test(
        game_name=GAME_NAME,
        tools=TOOLS,
        system_prompt=SYSTEM_PROMPT,
        game_prompt=GAME_PROMPT,
        # window_title=window_title,
    )

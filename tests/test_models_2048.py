"""
Test multiple VLM models playing 2048 with REAL game interactions.

Prerequisites:
- 2048 game open in browser
- MCP server running: uv run python server/mcp_server.py
- Window title configured in config.toml

Results saved to tests/results/2048/XXXX_timestamp.csv

Usage:
    uv run python tests/test_models_2048.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from tests.games.game_2048 import GAME_NAME, TOOLS, SYSTEM_PROMPT, GAME_PROMPT
from tests.runner import run_game_test


if __name__ == "__main__":
    run_game_test(
        game_name=GAME_NAME,
        tools=TOOLS,
        system_prompt=SYSTEM_PROMPT,
        game_prompt=GAME_PROMPT,
    )

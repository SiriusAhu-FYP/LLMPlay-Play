"""
Sokoban game test configuration.
"""

GAME_NAME = "sokoban"

TOOLS = [
    {"type": "function", "function": {"name": "move_up", "description": "Move player up. If facing a box, push it.", "parameters": {"properties": {}, "type": "object"}}},
    {"type": "function", "function": {"name": "move_down", "description": "Move player down. If facing a box, push it.", "parameters": {"properties": {}, "type": "object"}}},
    {"type": "function", "function": {"name": "move_left", "description": "Move player left. If facing a box, push it.", "parameters": {"properties": {}, "type": "object"}}},
    {"type": "function", "function": {"name": "move_right", "description": "Move player right. If facing a box, push it.", "parameters": {"properties": {}, "type": "object"}}},
    {"type": "function", "function": {"name": "reset_level", "description": "Reset level if stuck.", "parameters": {"properties": {}, "type": "object"}}},
]

SYSTEM_PROMPT = """You are a game-playing AI agent. Analyze the Sokoban game screenshot and execute actions using the provided tools.

## Instructions
1. Look at the game screenshot
2. Identify the player, boxes, and target locations
3. Choose your action and call the appropriate tool

IMPORTANT: You MUST call one of the move tools. Do not just describe what you would do - actually call the tool."""

GAME_PROMPT = """# Sokoban
Push boxes onto target locations. You can only push, not pull.

## Tools
- `move_up()` - move/push up
- `move_down()` - move/push down
- `move_left()` - move/push left
- `move_right()` - move/push right
- `reset_level()` - restart if stuck

## Strategy
- Plan ahead before pushing
- Avoid pushing boxes into corners (they get stuck)
- Work from outside edges inward
- Keep boxes mobile, don't block paths

Call ONE tool per turn."""

"""
2048 game test configuration.
"""

GAME_NAME = "2048"

TOOLS = [
    {"type": "function", "function": {"name": "move_up", "description": "Move tiles up.", "parameters": {"properties": {}, "type": "object"}}},
    {"type": "function", "function": {"name": "move_down", "description": "Move tiles down.", "parameters": {"properties": {}, "type": "object"}}},
    {"type": "function", "function": {"name": "move_left", "description": "Move tiles left.", "parameters": {"properties": {}, "type": "object"}}},
    {"type": "function", "function": {"name": "move_right", "description": "Move tiles right.", "parameters": {"properties": {}, "type": "object"}}},
    {"type": "function", "function": {"name": "game_victory", "description": "Declare victory when reaching 2048 tile.", "parameters": {"properties": {}, "type": "object"}}},
]

SYSTEM_PROMPT = """You are a game-playing AI agent. Analyze the 2048 game screenshot and execute actions using the provided tools.

## Instructions
1. Look at the game screenshot
2. Briefly analyze the current state (1-2 sentences)
3. Choose your action and call the appropriate tool

IMPORTANT: You MUST call one of the move tools. Do not just describe what you would do - actually call the tool."""

GAME_PROMPT = """# 2048 Game
Merge tiles to reach 2048. Same numbers merge when pushed together.

## Tools
- `move_up()` - slide tiles up
- `move_down()` - slide tiles down  
- `move_left()` - slide tiles left
- `move_right()` - slide tiles right
- `game_victory()` - call when you reach the 2048 tile

## Strategy
Keep highest tile in corner. Build chains along edges. Avoid random moves.

Call ONE tool per turn."""

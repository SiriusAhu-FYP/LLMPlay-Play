"""
2048 game test configuration.
"""

GAME_NAME = "2048"

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "execute_moves",
            "description": "Execute a sequence of moves. Plan multiple moves ahead and execute them all at once.",
            "parameters": {
                "type": "object",
                "properties": {
                    "moves": {
                        "type": "array",
                        "items": {"type": "string", "enum": ["up", "down", "left", "right"]},
                        "description": "List of move directions to execute in order",
                    }
                },
                "required": ["moves"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "game_victory",
            "description": "Declare victory when reaching 2048 tile.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]

SYSTEM_PROMPT = """You are a game-playing AI agent. Analyze the 2048 game screenshot and execute actions using the provided tools.

## Instructions
1. Look at the game screenshot
2. Analyze the current state and plan your moves
3. Call execute_moves with your planned sequence

IMPORTANT: Call execute_moves with a list of directions. Plan multiple moves ahead."""

GAME_PROMPT = """# 2048 Game
Merge tiles to reach 2048. Same numbers merge when pushed together.

## Tools
- `execute_moves(moves)` - Execute a sequence like ["left", "left", "down", "left"]
- `game_victory()` - Call when you reach 2048

## Strategy
1. Keep highest tile in corner (bottom-left recommended)
2. Build chains along edges
3. Plan multiple moves ahead

Analyze the board and execute your planned moves."""

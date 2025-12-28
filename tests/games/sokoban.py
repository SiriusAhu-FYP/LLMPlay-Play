"""
Sokoban game test configuration.
"""

GAME_NAME = "sokoban"

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "make_moves",
            "description": "Execute sequence: up/down/left/right.",
            "parameters": {
                "type": "object",
                "properties": {
                    "moves": {
                        "type": "array",
                        "items": {"type": "string", "enum": ["up", "down", "left", "right"]},
                        "description": "List of move directions",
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
            "description": "Call when all boxes are on targets.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]

SYSTEM_PROMPT = """You are a Sokoban puzzle solver.

## Rules
- Push boxes onto target locations
- You can only push, never pull
- Boxes in corners are stuck forever

## Instructions
1. Analyze the puzzle
2. Plan your moves
3. Call make_moves with your sequence

When all boxes are on targets: call game_victory."""

GAME_PROMPT = """# Sokoban

## Tools
- make_moves(moves) - Execute sequence like ["right", "up", "left"]
- game_victory() - Call when level is complete

## Strategy
1. Plan before moving
2. Avoid corners
3. Work from outside in

Execute your planned moves."""


MAX_ATTEMPTS = 50

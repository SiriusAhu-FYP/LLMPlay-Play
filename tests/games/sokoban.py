"""
Sokoban game test configuration.
Supports action sequences and victory detection.
"""

GAME_NAME = "sokoban"

# Tools for Sokoban - using execute_moves for sequences
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "execute_moves",
            "description": "Execute a sequence of moves. Plan your moves and execute them all at once.",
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
            "description": "Declare victory when all boxes are on target locations. Call this to end the game.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "reset_level",
            "description": "Reset the level if stuck or made a mistake.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]

SYSTEM_PROMPT = """You are a Sokoban puzzle solver. Analyze the game screenshot and plan your moves.

## Game Rules
- Push boxes (usually brown/orange squares) onto target locations (usually marked spots)
- You can only PUSH boxes, never pull
- You cannot push two boxes at once
- Boxes pushed into corners are stuck forever

## Instructions
1. Identify: player position, box positions, target locations, walls
2. Plan a sequence of moves to push boxes onto targets
3. Call execute_moves with your planned sequence

IMPORTANT: Call execute_moves with a list of directions. If all boxes are on targets, call game_victory."""

GAME_PROMPT = """# Sokoban Puzzle

## Tools
- `execute_moves(moves)` - Execute a sequence like ["right", "up", "up", "left"]
- `game_victory()` - Call when level is complete (all boxes on targets)
- `reset_level()` - Restart if stuck

## Strategy
1. Work backwards from targets
2. Keep boxes mobile (avoid corners)
3. Push boxes along walls toward targets
4. Plan multiple moves ahead

Analyze the screenshot and execute your planned moves."""


# Sokoban-specific test parameters
MAX_ATTEMPTS = 50  # Maximum move sequences before giving up

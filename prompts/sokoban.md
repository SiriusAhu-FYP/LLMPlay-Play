# Sokoban

Push boxes onto target locations. You can only push, not pull.

## Tools

- `execute_moves(moves)` - Execute a sequence of moves, e.g. ["right", "up", "up", "left"]
  Valid directions: "up", "down", "left", "right"
- `reset_level()` - Restart if stuck
- `game_victory()` - Call when all boxes are on targets

## Strategy

1. Plan the complete solution before moving
2. Avoid pushing boxes into corners (they get stuck)
3. Work from outside edges inward
4. Keep escape routes open

Analyze the puzzle and execute your planned moves.

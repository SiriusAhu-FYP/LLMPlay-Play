# Sokoban

Push boxes onto target locations. You can only push, not pull.

## Tools

- `make_moves(moves)` - Execute a sequence of moves, e.g. ["right", "up", "up", "left"]
  Valid directions: "up", "down", "left", "right"
- `reset_level()` - Restart if stuck
- `game_victory()` - IMPORTANT: Call this immediately when you see "Congratulations" or all boxes are on targets!

## Strategy

1. Plan the complete solution before moving
2. Avoid pushing boxes into corners (they get stuck)
3. Work from outside edges inward
4. Keep escape routes open

## Victory Condition

When you see "Congratulations" message or all boxes are on target locations:
**IMMEDIATELY call game_victory(). Do NOT call make_moves after victory.**

Analyze the puzzle and execute your planned moves.

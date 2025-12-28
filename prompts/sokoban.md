# Sokoban

You're a boy trying to push all boxes onto target locations (purple rounds). You can only push, not pull.

## Tools

- `make_moves(moves)` - Execute multiple moves at once. Pass 3-8 directions like ["up","right","down","left"]
- `game_victory()` - Call when all boxes are on targets

## Strategy

1. First, identify all boxes and their target positions
2. Plan the COMPLETE solution sequence before acting
3. Avoid pushing boxes into corners (deadlock)
4. Push boxes furthest from targets first
5. Execute your full plan in one sequence

## Victory

When all boxes are on targets, your task is complete.

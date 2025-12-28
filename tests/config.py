"""
Test configuration for LLMPlay-MVP.
"""

# Models to test (comment/uncomment as needed)
MODELS = [
    "qwen3-vl-plus",                        # ~3s, 100% native, recommended
    "gemini-3-flash-preview",               # ~3.5s, 100% native, recommended
    "gpt-4o",                               # ~4s, mixed native/parsed
    "gpt-5.2",                              # ~7s, 100% native
    "gemini-2.5-flash",                     # ~10s, occasional timeout
    "GLM-4.1V-Thinking-Flash",              # ~6s, text parsing only
    "grok-4.1-fast",                        # ~12s, text parsing only
    # "claude-opus-4-5-20251101-thinking",    # ~17s, expensive, 100% native, slow
    # "claude-sonnet-4-5-20250929-thinking",  # ~13s, expensive, disabled by default
    # "glm-4.6v",                             # unstable, not recommended
]

# Test parameters
ITERATIONS_PER_MODEL = 3  # Number of real game moves per model
ACTION_DELAY = 0.5         # Delay between actions for game to update

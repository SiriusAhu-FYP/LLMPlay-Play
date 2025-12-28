"""
Test multiple VLM models playing 2048 with REAL game interactions.

This script:
1. Captures actual game screenshots from the browser
2. Sends to each model for analysis
3. Executes actual keyboard actions via MCP server
4. Records performance metrics

Prerequisites:
- 2048 game open in browser
- MCP server running: uv run python server/mcp_server.py
- Window title configured in config.toml

Results saved to tests/results/2048/XXXX_timestamp.csv
"""

import os
import sys
import time
from datetime import datetime
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
from loguru import logger

from tests.base import ModelTestResult, save_results
from utils import (
    LLMClient,
    compress_image_bytes,
    capture_window,
    bring_window_to_front,
    create_mcp_client,
    parse_action_from_text,
)

load_dotenv()

# Models to test - prioritized by speed
MODELS_NATIVE_FAST = [
    "qwen3-vl-plus",       # ~3s per call
    "gemini-3-flash-preview",  # ~3.5s per call
    "gpt-4o",              # ~4s per call
]

MODELS_NATIVE_MEDIUM = [
    "gpt-5.2",             # ~7s per call
    "gemini-2.5-flash",    # ~10s per call
]

MODELS_NATIVE_SLOW = [
    "claude-sonnet-4-5-20250929-thinking",  # ~13s per call
    "claude-opus-4-5-20251101-thinking",    # ~15s+ per call
    "glm-4.6v",            # Unstable
]

MODELS_TEXT_PARSE = [
    "GLM-4.1V-Thinking-Flash",  # ~6s per call
    "grok-4.1-fast",            # ~12s per call
]

# Default: test fast + medium + text parse models
# Change this to test different sets
ALL_MODELS = MODELS_NATIVE_FAST + MODELS_NATIVE_MEDIUM + MODELS_TEXT_PARSE

# Test configuration
ITERATIONS_PER_MODEL = 10  # 10 real game moves per model
ACTION_DELAY = 0.5  # Delay between actions for game to update

# 2048 tools for LLM
TOOLS_2048 = [
    {"type": "function", "function": {"name": "move_up", "description": "Move tiles up.", "parameters": {"properties": {}, "type": "object"}}},
    {"type": "function", "function": {"name": "move_down", "description": "Move tiles down.", "parameters": {"properties": {}, "type": "object"}}},
    {"type": "function", "function": {"name": "move_left", "description": "Move tiles left.", "parameters": {"properties": {}, "type": "object"}}},
    {"type": "function", "function": {"name": "move_right", "description": "Move tiles right.", "parameters": {"properties": {}, "type": "object"}}},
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

## Strategy
Keep highest tile in corner. Build chains along edges. Avoid random moves.

Call ONE tool per turn."""


def test_model(
    model: str,
    llm_client: LLMClient,
    mcp_client,
    window_title: str,
) -> ModelTestResult:
    """Test a single model with real game interactions."""
    print(f"\n{'='*60}")
    print(f"Testing: {model}")
    print("=" * 60)

    result = ModelTestResult(
        model=model,
        game="2048",
        timestamp=datetime.now().isoformat(),
        iterations=ITERATIONS_PER_MODEL,
    )

    # Update LLM client model
    llm_client.model = model

    total_time = 0.0

    for i in range(ITERATIONS_PER_MODEL):
        print(f"  [{i+1}/{ITERATIONS_PER_MODEL}] ", end="", flush=True)

        # Capture real screenshot
        screenshot_bytes = capture_window(window_title)
        if screenshot_bytes is None:
            print("ERROR: Failed to capture screenshot")
            result.failed_calls += 1
            result.errors.append("Screenshot failed")
            continue

        image_data = compress_image_bytes(screenshot_bytes)

        # Build messages
        messages = [
            {"role": "system", "content": f"{SYSTEM_PROMPT}\n\n{GAME_PROMPT}"},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": f"Move {i+1}. Analyze and make your move."},
                    {"type": "image_url", "image_url": {"url": image_data}},
                ],
            },
        ]

        try:
            t_start = time.time()
            response = llm_client.chat_with_tools(
                messages=messages,
                tools=TOOLS_2048,
                temperature=0.3,
            )
            elapsed = time.time() - t_start
            total_time += elapsed

            action_executed = False

            # Check for native tool calls
            if response.has_tool_calls:
                tc = response.tool_calls[0]
                try:
                    mcp_client.call_tool(tc.name, tc.arguments)
                    print(f"NATIVE: {tc.name} ({elapsed:.2f}s)")
                    result.native_tool_calls += 1
                    action_executed = True
                except Exception as e:
                    print(f"EXEC ERROR: {e}")
                    result.failed_calls += 1
                    result.errors.append(f"Exec: {str(e)[:30]}")

            # Fallback to text parsing
            if not action_executed and response.content:
                parsed = parse_action_from_text(response.content)
                if parsed:
                    try:
                        mcp_client.call_tool(parsed, {})
                        print(f"PARSED: {parsed} ({elapsed:.2f}s)")
                        result.parsed_tool_calls += 1
                        action_executed = True
                    except Exception as e:
                        print(f"EXEC ERROR: {e}")
                        result.failed_calls += 1
                        result.errors.append(f"Exec: {str(e)[:30]}")

            if not action_executed:
                print(f"FAILED: no action ({elapsed:.2f}s)")
                result.failed_calls += 1

            # Wait for game to update
            time.sleep(ACTION_DELAY)

        except Exception as e:
            print(f"ERROR: {e}")
            result.failed_calls += 1
            result.errors.append(str(e)[:50])
            time.sleep(ACTION_DELAY)

    result.total_duration_s = round(total_time, 2)
    successful = result.native_tool_calls + result.parsed_tool_calls
    if successful > 0:
        result.avg_call_duration_s = round(total_time / successful, 2)

    print(f"\n  Summary: {result.native_tool_calls} native, {result.parsed_tool_calls} parsed, {result.failed_calls} failed")
    print(f"  Success rate: {result.success_rate:.1f}%")
    print(f"  Total time: {result.total_duration_s:.2f}s, Avg: {result.avg_call_duration_s:.2f}s")

    return result


def main():
    """Run tests for all models with real game interactions."""
    import tomllib

    # Load config
    config_path = Path(__file__).parent.parent / "config.toml"
    with open(config_path, "rb") as f:
        config = tomllib.load(f)

    # Get settings
    api_key = os.getenv("LLM_API_KEY")
    if not api_key:
        print("ERROR: LLM_API_KEY not set in .env")
        sys.exit(1)

    base_url = config.get("llm", {}).get("base_url", "https://www.dmxapi.cn/v1/")
    window_title = config.get("game", {}).get("window_title", "")
    mcp_url = config.get("mcp", {}).get("server_url", "http://localhost:8008")

    if not window_title:
        print("ERROR: window_title not configured in config.toml")
        sys.exit(1)

    print("=" * 60)
    print("LLMPlay-MVP Model Test: 2048 (REAL GAME)")
    print(f"Testing {len(ALL_MODELS)} models, {ITERATIONS_PER_MODEL} moves each")
    print(f"Window: {window_title}")
    print(f"MCP Server: {mcp_url}")
    print("=" * 60)

    # Focus game window
    print("\nFocusing game window...")
    if not bring_window_to_front(window_title):
        print(f"ERROR: Could not find window: {window_title}")
        print("Run: uv run python -m utils.window_discovery")
        sys.exit(1)

    time.sleep(1)

    # Connect to MCP server
    print("Connecting to MCP server...")
    try:
        mcp_client = create_mcp_client(mcp_url)
        tools = mcp_client.get_tools_for_llm()
        print(f"Available tools: {[t['function']['name'] for t in tools]}")
    except Exception as e:
        print(f"ERROR: Failed to connect to MCP server: {e}")
        print("Make sure MCP server is running: uv run python server/mcp_server.py")
        sys.exit(1)

    # Create LLM client (model will be updated per test)
    llm_client = LLMClient(
        base_url=base_url,
        api_key=api_key,
        model=ALL_MODELS[0],  # Will be updated per test
    )

    # Disable verbose logging during tests
    logger.remove()
    logger.add(sys.stderr, level="WARNING")

    results = []
    for model in ALL_MODELS:
        try:
            # Focus window before each model test
            bring_window_to_front(window_title)
            time.sleep(0.5)

            result = test_model(model, llm_client, mcp_client, window_title)
            results.append(result)

            # Brief pause between models
            print("\n  Pausing 2s before next model...")
            time.sleep(2)

        except KeyboardInterrupt:
            print("\n\nInterrupted by user")
            break
        except Exception as e:
            print(f"\nFailed to test {model}: {e}")
            results.append(
                ModelTestResult(
                    model=model,
                    game="2048",
                    timestamp=datetime.now().isoformat(),
                    errors=[str(e)[:100]],
                )
            )

    # Save results
    if results:
        filepath = save_results(results, "2048")
        print(f"\n{'='*60}")
        print(f"Results saved to: {filepath}")
        print("=" * 60)

        # Print summary table
        print("\n" + "=" * 90)
        print(f"{'Model':<40} {'Native':>8} {'Parsed':>8} {'Failed':>8} {'Rate':>8} {'Avg(s)':>8}")
        print("-" * 90)
        for r in results:
            print(f"{r.model:<40} {r.native_tool_calls:>8} {r.parsed_tool_calls:>8} {r.failed_calls:>8} {r.success_rate:>7.1f}% {r.avg_call_duration_s:>8.2f}")
        print("=" * 90)


if __name__ == "__main__":
    main()

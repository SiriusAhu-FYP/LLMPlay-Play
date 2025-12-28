"""
Test multiple VLM models playing Sokoban with REAL game interactions.

Unlike 2048, Sokoban tests focus on:
- Whether the model can complete the level
- Total moves taken to complete
- Number of attempts (LLM requests) needed

Prerequisites:
- Sokoban game open in browser
- MCP server running: uv run python server/mcp_server.py
- Window title configured in config.toml

Results saved to tests/results/sokoban/XXXX_timestamp.csv

Usage:
    uv run python tests/test_models_sokoban.py
"""

import os
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
from loguru import logger

from tests.base import SokobanTestResult, save_sokoban_results
from tests.config import MODELS
from tests.games.sokoban import (
    GAME_NAME,
    TOOLS,
    SYSTEM_PROMPT,
    GAME_PROMPT,
    MAX_ATTEMPTS,
)
from utils import (
    LLMClient,
    compress_image_bytes,
    capture_window,
    bring_window_to_front,
    create_mcp_client,
)

load_dotenv()


def test_model_sokoban(
    model: str,
    llm_client: LLMClient,
    mcp_client,
    window_title: str,
    max_attempts: int = MAX_ATTEMPTS,
) -> SokobanTestResult:
    """Test a single model on Sokoban level."""
    print(f"\n{'='*60}")
    print(f"Testing: {model}")
    print(f"Max attempts: {max_attempts}")
    print("=" * 60)

    result = SokobanTestResult(
        model=model,
        timestamp=datetime.now().isoformat(),
    )

    llm_client.model = model
    total_time = 0.0
    attempt = 0

    while attempt < max_attempts:
        attempt += 1
        print(f"  [Attempt {attempt}/{max_attempts}] ", end="", flush=True)

        # Capture screenshot
        screenshot_bytes = capture_window(window_title)
        if screenshot_bytes is None:
            print("ERROR: Screenshot failed")
            result.errors.append("Screenshot failed")
            continue

        image_data = compress_image_bytes(screenshot_bytes)

        messages = [
            {"role": "system", "content": f"{SYSTEM_PROMPT}\n\n{GAME_PROMPT}"},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": f"Attempt {attempt}. Analyze the puzzle and execute your moves."},
                    {"type": "image_url", "image_url": {"url": image_data}},
                ],
            },
        ]

        try:
            t_start = time.time()
            response = llm_client.chat_with_tools(
                messages=messages,
                tools=TOOLS,
                temperature=0.3,
            )
            elapsed = time.time() - t_start
            total_time += elapsed

            if not response.has_tool_calls:
                print(f"NO TOOL ({elapsed:.2f}s)")
                result.errors.append("No tool call")
                time.sleep(0.5)
                continue

            tc = response.tool_calls[0]
            tool_name = tc.name
            tool_args = tc.arguments

            # Handle different tools
            if tool_name == "game_victory":
                print(f"VICTORY! ({elapsed:.2f}s)")
                result.completed = True
                result.attempts = attempt
                break

            elif tool_name == "reset_level":
                print(f"RESET ({elapsed:.2f}s)")
                result.resets += 1
                try:
                    mcp_client.call_tool("reset_level", {})
                except Exception as e:
                    result.errors.append(f"Reset failed: {str(e)[:20]}")
                time.sleep(0.5)

            elif tool_name == "execute_moves":
                moves = tool_args.get("moves", [])
                move_count = len(moves)
                try:
                    exec_result = mcp_client.call_tool("execute_moves", {"moves": moves})
                    result.total_moves += move_count
                    print(f"MOVES: {move_count} ({elapsed:.2f}s) -> {moves[:5]}{'...' if len(moves) > 5 else ''}")
                except Exception as e:
                    print(f"EXEC ERROR: {e}")
                    result.errors.append(f"Exec: {str(e)[:20]}")
                time.sleep(0.3)

            else:
                # Single move tools (fallback)
                print(f"{tool_name} ({elapsed:.2f}s)")
                try:
                    mcp_client.call_tool(tool_name, tool_args)
                    result.total_moves += 1
                except Exception as e:
                    result.errors.append(f"Exec: {str(e)[:20]}")
                time.sleep(0.3)

        except Exception as e:
            print(f"ERROR: {e}")
            result.errors.append(str(e)[:50])
            time.sleep(0.5)

    result.attempts = attempt
    result.total_duration_s = round(total_time, 2)
    if attempt > 0:
        result.avg_attempt_duration_s = round(total_time / attempt, 2)

    # Summary
    print(f"\n  {'COMPLETED!' if result.completed else 'NOT COMPLETED'}")
    print(f"  Total moves: {result.total_moves}")
    print(f"  Attempts: {result.attempts}")
    print(f"  Resets: {result.resets}")
    print(f"  Time: {result.total_duration_s:.2f}s")

    return result


def main():
    """Run Sokoban tests for all models."""
    import tomllib

    # Load config
    config_path = Path(__file__).parent.parent / "config.toml"
    with open(config_path, "rb") as f:
        config = tomllib.load(f)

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
    print("LLMPlay-MVP Sokoban Test")
    print(f"Testing {len(MODELS)} models")
    print(f"Max attempts per model: {MAX_ATTEMPTS}")
    print(f"Window: {window_title}")
    print("=" * 60)

    # Focus window
    print("\nFocusing game window...")
    if not bring_window_to_front(window_title):
        print(f"ERROR: Could not find window: {window_title}")
        sys.exit(1)

    time.sleep(1)

    # Connect to MCP
    print("Connecting to MCP server...")
    try:
        mcp_client = create_mcp_client(mcp_url)
        tools = mcp_client.get_tools_for_llm()
        print(f"Available tools: {[t['function']['name'] for t in tools]}")
    except Exception as e:
        print(f"ERROR: Failed to connect to MCP server: {e}")
        sys.exit(1)

    llm_client = LLMClient(
        base_url=base_url,
        api_key=api_key,
        model=MODELS[0],
    )

    # Reduce logging
    logger.remove()
    logger.add(sys.stderr, level="WARNING")

    results = []
    for model in MODELS:
        try:
            bring_window_to_front(window_title)
            time.sleep(0.5)

            # Reset level before each model
            print(f"\nResetting level for {model}...")
            try:
                mcp_client.call_tool("reset_level", {})
            except:
                pass
            time.sleep(1)

            result = test_model_sokoban(
                model=model,
                llm_client=llm_client,
                mcp_client=mcp_client,
                window_title=window_title,
            )
            results.append(result)

            print("\n  Pausing 3s before next model...")
            time.sleep(3)

        except KeyboardInterrupt:
            print("\n\nInterrupted by user")
            break
        except Exception as e:
            print(f"\nFailed to test {model}: {e}")
            results.append(
                SokobanTestResult(
                    model=model,
                    timestamp=datetime.now().isoformat(),
                    errors=[str(e)[:100]],
                )
            )

    # Save results
    if results:
        filepath = save_sokoban_results(results)
        print(f"\n{'='*60}")
        print(f"Results saved to: {filepath}")
        print("=" * 60)

        # Print summary
        print("\n" + "=" * 90)
        print(f"{'Model':<40} {'Done':>6} {'Moves':>8} {'Attempts':>10} {'Resets':>8} {'Time(s)':>10}")
        print("-" * 90)
        for r in results:
            done = "YES" if r.completed else "NO"
            print(f"{r.model:<40} {done:>6} {r.total_moves:>8} {r.attempts:>10} {r.resets:>8} {r.total_duration_s:>10.2f}")
        print("=" * 90)


if __name__ == "__main__":
    main()

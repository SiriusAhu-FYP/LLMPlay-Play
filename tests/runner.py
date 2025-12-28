"""
Shared test runner for all games.
"""

import os
import sys
import time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from loguru import logger

from tests.base import ModelTestResult, save_results
from tests.config import MODELS, ITERATIONS_PER_MODEL, ACTION_DELAY

# Add parent to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from utils import (
    LLMClient,
    compress_image_bytes,
    capture_window,
    bring_window_to_front,
    create_mcp_client,
    parse_action_from_text,
)


def test_model(
    model: str,
    game_name: str,
    tools: list[dict],
    system_prompt: str,
    game_prompt: str,
    llm_client: LLMClient,
    mcp_client,
    window_title: str,
    iterations: int = ITERATIONS_PER_MODEL,
) -> ModelTestResult:
    """Test a single model with real game interactions."""
    print(f"\n{'='*60}")
    print(f"Testing: {model}")
    print("=" * 60)

    result = ModelTestResult(
        model=model,
        game=game_name,
        timestamp=datetime.now().isoformat(),
        iterations=iterations,
    )

    llm_client.model = model
    total_time = 0.0

    for i in range(iterations):
        print(f"  [{i+1}/{iterations}] ", end="", flush=True)

        # Capture screenshot
        screenshot_bytes = capture_window(window_title)
        if screenshot_bytes is None:
            print("ERROR: Failed to capture screenshot")
            result.failed_calls += 1
            result.errors.append("Screenshot failed")
            continue

        image_data = compress_image_bytes(screenshot_bytes)

        messages = [
            {"role": "system", "content": f"{system_prompt}\n\n{game_prompt}"},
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
                tools=tools,
                temperature=0.3,
            )
            elapsed = time.time() - t_start
            total_time += elapsed

            action_executed = False

            # Native tool calls
            if response.has_tool_calls:
                tc = response.tool_calls[0]
                tool_name = tc.name
                tool_args = tc.arguments
                
                # Handle game_victory
                if tool_name == "game_victory":
                    print(f"VICTORY! ({elapsed:.2f}s)")
                    result.native_tool_calls += 1
                    result.notes = "Victory declared"
                    break
                
                try:
                    mcp_client.call_tool(tool_name, tool_args)
                    # Show move count for execute_moves
                    if tool_name == "execute_moves":
                        moves = tool_args.get("moves", [])
                        print(f"NATIVE: {len(moves)} moves ({elapsed:.2f}s)")
                    else:
                        print(f"NATIVE: {tool_name} ({elapsed:.2f}s)")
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
                        # Wrap single action in execute_moves
                        mcp_client.call_tool("execute_moves", {"moves": [parsed]})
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


def run_game_test(
    game_name: str,
    tools: list[dict],
    system_prompt: str,
    game_prompt: str,
    window_title: str | None = None,
    models: list[str] | None = None,
):
    """Run tests for a game with specified models."""
    import tomllib

    load_dotenv()

    # Load config
    config_path = Path(__file__).parent.parent / "config.toml"
    with open(config_path, "rb") as f:
        config = tomllib.load(f)

    api_key = os.getenv("LLM_API_KEY")
    if not api_key:
        print("ERROR: LLM_API_KEY not set in .env")
        sys.exit(1)

    base_url = config.get("llm", {}).get("base_url", "https://www.dmxapi.cn/v1/")
    mcp_url = config.get("mcp", {}).get("server_url", "http://localhost:8008")

    # Use provided window title or from config
    if window_title is None:
        window_title = config.get("game", {}).get("window_title", "")

    if not window_title:
        print("ERROR: window_title not configured")
        sys.exit(1)

    test_models = models or MODELS

    print("=" * 60)
    print(f"LLMPlay-MVP Model Test: {game_name} (REAL GAME)")
    print(f"Testing {len(test_models)} models, {ITERATIONS_PER_MODEL} moves each")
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
        available_tools = mcp_client.get_tools_for_llm()
        print(f"Available tools: {[t['function']['name'] for t in available_tools]}")
    except Exception as e:
        print(f"ERROR: Failed to connect to MCP server: {e}")
        sys.exit(1)

    llm_client = LLMClient(
        base_url=base_url,
        api_key=api_key,
        model=test_models[0],
    )

    # Reduce logging
    logger.remove()
    logger.add(sys.stderr, level="WARNING")

    results = []
    for model in test_models:
        try:
            bring_window_to_front(window_title)
            time.sleep(0.5)

            result = test_model(
                model=model,
                game_name=game_name,
                tools=tools,
                system_prompt=system_prompt,
                game_prompt=game_prompt,
                llm_client=llm_client,
                mcp_client=mcp_client,
                window_title=window_title,
            )
            results.append(result)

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
                    game=game_name,
                    timestamp=datetime.now().isoformat(),
                    errors=[str(e)[:100]],
                )
            )

    # Save results
    if results:
        filepath = save_results(results, game_name)
        print(f"\n{'='*60}")
        print(f"Results saved to: {filepath}")
        print("=" * 60)

        # Print summary
        print("\n" + "=" * 90)
        print(f"{'Model':<40} {'Native':>8} {'Parsed':>8} {'Failed':>8} {'Rate':>8} {'Avg(s)':>8}")
        print("-" * 90)
        for r in results:
            print(f"{r.model:<40} {r.native_tool_calls:>8} {r.parsed_tool_calls:>8} {r.failed_calls:>8} {r.success_rate:>7.1f}% {r.avg_call_duration_s:>8.2f}")
        print("=" * 90)

    return results

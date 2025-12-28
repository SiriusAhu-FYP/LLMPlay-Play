"""
Test multiple VLM models playing 2048.

This script tests each model's ability to:
1. Analyze game screenshots
2. Call tools (native function calling or text parsing fallback)
3. Execute game actions

Results are saved to tests/results/2048/XXXX_timestamp.csv
"""

import base64
import io
import json
import os
import sys
import time
from datetime import datetime

import requests
from dotenv import load_dotenv
from PIL import Image, ImageDraw

# Add parent directory to path for imports
sys.path.insert(0, str(__file__).rsplit("tests", 1)[0])

from tests.base import ModelTestResult, save_results
from utils.action_parser import parse_action_from_text

load_dotenv()

# Models to test
MODELS_NATIVE = [
    "gpt-4o",
    "gpt-5.2",
    "qwen3-vl-plus",
    "glm-4.6v",
    "claude-opus-4-5-20251101-thinking",
    "claude-sonnet-4-5-20250929-thinking",
    "gemini-2.5-flash",
    "gemini-3-flash-preview",
]

MODELS_TEXT_PARSE = [
    "GLM-4.1V-Thinking-Flash",
    "grok-4.1-fast",
]

ALL_MODELS = MODELS_NATIVE + MODELS_TEXT_PARSE

# Test configuration
ITERATIONS_PER_MODEL = 5
API_TIMEOUT = 60

# 2048 tools
TOOLS_2048 = [
    {"type": "function", "function": {"name": "move_up", "description": "Move tiles up.", "parameters": {"properties": {}, "type": "object"}}},
    {"type": "function", "function": {"name": "move_down", "description": "Move tiles down.", "parameters": {"properties": {}, "type": "object"}}},
    {"type": "function", "function": {"name": "move_left", "description": "Move tiles left.", "parameters": {"properties": {}, "type": "object"}}},
    {"type": "function", "function": {"name": "move_right", "description": "Move tiles right.", "parameters": {"properties": {}, "type": "object"}}},
]

SYSTEM_PROMPT = """You are a game-playing AI. Analyze the screenshot and call a tool.

IMPORTANT: You MUST call one of the move tools. Do not just describe what you would do."""


def create_test_image() -> str:
    """Create a simple 2048-like test image."""
    img = Image.new("RGB", (400, 400), color="#bbada0")
    draw = ImageDraw.Draw(img)

    # Draw grid
    cell_size = 90
    margin = 10
    for row in range(4):
        for col in range(4):
            x = margin + col * (cell_size + margin)
            y = margin + row * (cell_size + margin)
            color = "#cdc1b4" if (row + col) % 3 != 0 else "#eee4da"
            draw.rectangle([x, y, x + cell_size, y + cell_size], fill=color)

    # Add some numbers
    draw.text((45, 45), "2", fill="#776e65")
    draw.text((145, 45), "4", fill="#776e65")
    draw.text((45, 145), "8", fill="#f9f6f2")
    draw.text((145, 145), "16", fill="#f9f6f2")

    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    img_base64 = base64.b64encode(buffer.getvalue()).decode("utf-8")
    return f"data:image/png;base64,{img_base64}"


def test_model(model: str, api_key: str, base_url: str, image_url: str) -> ModelTestResult:
    """Test a single model."""
    print(f"\n{'='*60}")
    print(f"Testing: {model}")
    print("=" * 60)

    result = ModelTestResult(
        model=model,
        game="2048",
        timestamp=datetime.now().isoformat(),
        iterations=ITERATIONS_PER_MODEL,
    )

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    total_time = 0.0

    for i in range(ITERATIONS_PER_MODEL):
        print(f"  Iteration {i+1}/{ITERATIONS_PER_MODEL}...", end=" ", flush=True)

        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": f"Iteration {i+1}. Make your move."},
                        {"type": "image_url", "image_url": {"url": image_url}},
                    ],
                },
            ],
            "tools": TOOLS_2048,
            "temperature": 0.3,
            "max_tokens": 500,
        }

        try:
            t_start = time.time()
            resp = requests.post(
                f"{base_url}/chat/completions",
                headers=headers,
                json=payload,
                timeout=API_TIMEOUT,
            )
            elapsed = time.time() - t_start
            total_time += elapsed

            if resp.status_code != 200:
                print(f"ERROR: HTTP {resp.status_code}")
                result.failed_calls += 1
                result.errors.append(f"HTTP {resp.status_code}")
                continue

            data = resp.json()
            choice = data.get("choices", [{}])[0]
            message = choice.get("message", {})
            finish_reason = choice.get("finish_reason", "")
            content = message.get("content", "") or ""
            tool_calls = message.get("tool_calls", [])

            if tool_calls:
                # Native function calling worked
                tool_name = tool_calls[0].get("function", {}).get("name", "?")
                print(f"NATIVE: {tool_name} ({elapsed:.2f}s)")
                result.native_tool_calls += 1
            elif content:
                # Try text parsing
                parsed = parse_action_from_text(content)
                if parsed:
                    print(f"PARSED: {parsed} ({elapsed:.2f}s)")
                    result.parsed_tool_calls += 1
                else:
                    print(f"FAILED: no action in text ({elapsed:.2f}s)")
                    result.failed_calls += 1
            else:
                print(f"FAILED: empty response ({elapsed:.2f}s)")
                result.failed_calls += 1

        except requests.Timeout:
            print("TIMEOUT")
            result.failed_calls += 1
            result.errors.append("Timeout")
        except Exception as e:
            print(f"ERROR: {e}")
            result.failed_calls += 1
            result.errors.append(str(e)[:50])

    result.total_duration_s = round(total_time, 2)
    successful = result.native_tool_calls + result.parsed_tool_calls
    if successful > 0:
        result.avg_call_duration_s = round(total_time / successful, 2)

    print(f"\n  Summary: {result.native_tool_calls} native, {result.parsed_tool_calls} parsed, {result.failed_calls} failed")
    print(f"  Success rate: {result.success_rate:.1f}%")
    print(f"  Total time: {result.total_duration_s:.2f}s, Avg: {result.avg_call_duration_s:.2f}s")

    return result


def main():
    """Run tests for all models."""
    api_key = os.getenv("LLM_API_KEY")
    if not api_key:
        print("ERROR: LLM_API_KEY not set in .env")
        sys.exit(1)

    base_url = "https://www.dmxapi.cn/v1"

    print("=" * 60)
    print("LLMPlay-MVP Model Test: 2048")
    print(f"Testing {len(ALL_MODELS)} models, {ITERATIONS_PER_MODEL} iterations each")
    print("=" * 60)

    # Create test image once
    image_url = create_test_image()
    print(f"Created test image ({len(image_url)} bytes)")

    results = []
    for model in ALL_MODELS:
        try:
            result = test_model(model, api_key, base_url, image_url)
            results.append(result)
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
        print("\n" + "=" * 80)
        print(f"{'Model':<40} {'Native':>8} {'Parsed':>8} {'Failed':>8} {'Rate':>8} {'Avg(s)':>8}")
        print("-" * 80)
        for r in results:
            print(f"{r.model:<40} {r.native_tool_calls:>8} {r.parsed_tool_calls:>8} {r.failed_calls:>8} {r.success_rate:>7.1f}% {r.avg_call_duration_s:>8.2f}")
        print("=" * 80)


if __name__ == "__main__":
    main()

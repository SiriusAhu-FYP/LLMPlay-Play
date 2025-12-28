"""
LLMPlay-MVP main entry point.
Game loop that captures screenshots, sends to VLM, and executes actions via MCP.
"""

import json
import os
import sys
import time
import tomllib
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from loguru import logger

from prompts import load_system_prompt, load_game_prompt
from utils import (
    LLMClient,
    ToolCall,
    compress_image_bytes,
    capture_window,
    bring_window_to_front,
    click_window_center,
    focus_and_click,
    save_screenshot,
    create_mcp_client,
    extract_directions,
)

load_dotenv()


def load_config() -> dict:
    """Load configuration from config.toml."""
    config_path = Path(__file__).parent / "config.toml"
    if not config_path.exists():
        logger.error(f"Config file not found: {config_path}")
        sys.exit(1)

    with open(config_path, "rb") as f:
        return tomllib.load(f)


def setup_logging(config: dict) -> Path:
    """Setup logging with loguru. Returns log directory path."""
    log_config = config.get("logging", {})
    level = log_config.get("level", "INFO")
    base_dir = Path(log_config.get("directory", "logs"))

    now = datetime.now()
    date_str = now.strftime("%Y-%m-%d")
    session_str = now.strftime("%Y%m%d_%H%M%S")
    log_dir = base_dir / date_str / session_str
    log_dir.mkdir(parents=True, exist_ok=True)

    logger.remove()
    logger.add(sys.stderr, level=level)
    logger.add(log_dir / "terminal.log", level="DEBUG", rotation="10 MB")

    logger.info(f"Log directory: {log_dir}")
    return log_dir


def get_api_key(config: dict) -> str:
    """Get API key from config or environment."""
    api_key = config.get("llm", {}).get("api_key", "")

    if api_key.startswith("${") and api_key.endswith("}"):
        env_var = api_key[2:-1]
        api_key = os.getenv(env_var, "")

    if not api_key:
        api_key = os.getenv("LLM_API_KEY", "")

    if not api_key:
        logger.error("No API key found. Set LLM_API_KEY in .env or config.toml")
        sys.exit(1)

    return api_key


def build_decision_history(decision_history: list[dict]) -> str:
    """
    Build a human-readable summary of recent decisions and their outcomes.
    
    Args:
        decision_history: List of {moves: [...], result: {...}, reasoning: str} dicts
    
    Returns:
        Formatted string summarizing recent decisions for reflection
    """
    if not decision_history:
        return ""
    
    lines = ["## Your Recent Decisions\n"]
    
    for i, decision in enumerate(decision_history[-5:], 1):  # Last 5 decisions
        moves = decision.get("moves", [])
        result = decision.get("result", {})
        reasoning = decision.get("reasoning", "")
        
        executed = result.get("executed", 0)
        total = result.get("total", 0)
        
        lines.append(f"**Turn {i}**:")
        if reasoning:
            lines.append(f"- Reasoning: {reasoning[:200]}...")
        lines.append(f"- Moves: {' → '.join(moves)}")
        lines.append(f"- Result: {executed}/{total} moves executed successfully")
        lines.append("")
    
    lines.append("Reflect on these decisions: What worked? What didn't? How should you adjust?\n")
    
    return "\n".join(lines)


def build_messages(
    system_prompt: str,
    game_prompt: str,
    image_data: str,
    decision_history: list[dict],
    iteration: int = 1,
) -> list[dict]:
    """
    Build messages list for LLM request with rich context for reflection.
    
    This provides the LLM with:
    1. System + game prompts
    2. Recent decision history (moves, reasoning, results)
    3. Current game state screenshot
    """
    messages = [{"role": "system", "content": f"{system_prompt}\n\n{game_prompt}"}]
    
    # Build context with decision history for reflection
    if iteration == 1:
        context = "This is the starting state. Analyze the game and plan your first moves."
    else:
        # Include decision history for reflection
        history_summary = build_decision_history(decision_history)
        context = f"Turn {iteration}.\n\n{history_summary}\nNow analyze the current state and decide your next moves."
    
    # Add current screenshot with context
    messages.append(
        {
            "role": "user",
            "content": [
                {"type": "text", "text": context},
                {"type": "image_url", "image_url": {"url": image_data}},
            ],
        }
    )
    
    return messages


def game_loop(
    llm_client: LLMClient,
    mcp_client,
    window_title: str,
    system_prompt: str,
    game_prompt: str,
    max_iterations: int,
    log_dir: Path,
    save_screenshots: bool,
):
    """Main game loop with tool calling."""
    screenshots_dir = log_dir / "screenshots"
    iteration = 0

    # Get available tools from MCP server
    logger.info("Fetching tools from MCP server...")
    try:
        tools = mcp_client.get_tools_for_llm()
        logger.info(f"Available tools: {[t['function']['name'] for t in tools]}")
    except Exception as e:
        logger.error(f"Failed to connect to MCP server: {e}")
        logger.error("Make sure MCP server is running: uv run python -m server.mcp_server")
        return

    logger.info("Starting game loop...")
    logger.info(f"Max iterations: {max_iterations if max_iterations > 0 else 'unlimited'}")

    # Decision history for reflection (different from raw conversation history)
    # Each entry: {moves: [...], result: {...}, reasoning: str}
    decision_history: list[dict] = []
    no_tool_count = 0  # Track consecutive failures to call tools

    while True:
        iteration += 1
        logger.info(f"=== Iteration {iteration} ===")

        if max_iterations > 0 and iteration > max_iterations:
            logger.info(f"Reached max iterations ({max_iterations})")
            break

        # Ensure window is focused and ready (handles notifications/interruptions)
        focus_and_click(window_title)
        time.sleep(0.2)

        # Capture screenshot
        screenshot_bytes = capture_window(window_title)
        if screenshot_bytes is None:
            logger.error("Failed to capture screenshot")
            time.sleep(1)
            continue

        if save_screenshots:
            screenshot_path = screenshots_dir / f"iter_{iteration:04d}.png"
            save_screenshot(screenshot_bytes, screenshot_path)

        # Compress image
        image_data = compress_image_bytes(screenshot_bytes)

        # Build messages with decision history for reflection
        messages = build_messages(
            system_prompt, game_prompt, image_data, decision_history, iteration
        )

        # Call LLM with tools
        logger.info("Sending to LLM...")

        def on_chunk(chunk: str):
            print(chunk, end="", flush=True)

        try:
            response = llm_client.chat_with_tools(
                messages=messages,
                tools=tools,
                temperature=0.3,
                stream_callback=on_chunk,
            )
        except Exception as e:
            logger.error(f"LLM request failed: {e}")
            time.sleep(2)
            continue

        print()  # Newline after streaming

        # Log response summary
        if response.content:
            logger.info(f"LLM content: {response.content[:100]}...")
        
        # If no content but has tool calls, print tool call info for visibility
        if not response.content and response.has_tool_calls:
            for tc in response.tool_calls:
                if tc.name == "make_moves":
                    moves = tc.arguments.get("moves", [])
                    print(f"[Action] {' → '.join(moves)}")
                elif tc.name == "game_victory":
                    print("[Action] 🎉 Victory declared!")
                else:
                    print(f"[Action] {tc.name}({tc.arguments})")

        # Process tool calls
        if response.has_tool_calls:
            no_tool_count = 0  # Reset on success
            logger.info(f"Tool calls: {len(response.tool_calls)}")

            # Execute each tool call and record decision
            for tc in response.tool_calls:
                tool_name = tc.name
                tool_args = tc.arguments
                
                # Check for game victory
                if tool_name == "game_victory":
                    logger.info("Game victory declared!")
                    logger.info("Game loop finished - Victory!")
                    return  # Exit game loop
                
                # Log execution
                if tool_name == "make_moves":
                    moves = tool_args.get("moves", [])
                    logger.info(f"Executing: {tool_name} with {len(moves)} moves: {moves}")
                else:
                    logger.info(f"Executing: {tool_name}({tool_args})")

                try:
                    result = mcp_client.call_tool(tool_name, tool_args)
                    logger.info(f"Result: {result}")
                    
                    # Record decision for reflection in next iteration
                    if tool_name == "make_moves":
                        try:
                            result_dict = json.loads(result)
                        except (json.JSONDecodeError, TypeError):
                            result_dict = {"executed": 0, "total": len(moves), "error": str(result)}
                        
                        decision_history.append({
                            "moves": moves,
                            "result": result_dict,
                            "reasoning": response.content[:500] if response.content else "",
                        })
                        
                except Exception as e:
                    logger.error(f"Tool execution failed: {e}")
                    # Record failed decision
                    if tool_name == "make_moves":
                        decision_history.append({
                            "moves": tool_args.get("moves", []),
                            "result": {"executed": 0, "total": 0, "error": str(e)},
                            "reasoning": response.content[:500] if response.content else "",
                        })

            # Wait for action to take effect
            time.sleep(0.3)

        else:
            # No tool calls - try parsing directions from text (fallback for models without function calling)
            directions = extract_directions(response.content)
            
            if directions:
                logger.info(f"Parsed directions from text: {directions}")
                no_tool_count = 0  # Reset on success
                
                # Create a synthetic tool call with all directions
                try:
                    result = mcp_client.call_tool("make_moves", {"moves": directions})
                    logger.info(f"Result: {result}")
                    
                    # Record decision for reflection
                    try:
                        result_dict = json.loads(result)
                    except (json.JSONDecodeError, TypeError):
                        result_dict = {"executed": 0, "total": len(directions), "error": str(result)}
                    
                    decision_history.append({
                        "moves": directions,
                        "result": result_dict,
                        "reasoning": response.content[:500] if response.content else "",
                    })
                    
                except Exception as e:
                    logger.error(f"Tool execution failed: {e}")
                
                time.sleep(0.3)
            else:
                # No direction found at all
                no_tool_count += 1
                logger.warning(f"No direction found in response ({no_tool_count}/3)")

                if no_tool_count >= 3:
                    logger.error("Model failed to provide directions 3 times.")
                    logger.error("Supported models: gpt-4o, gpt-5.2, qwen3-vl-plus, claude-sonnet-4")
                    break

                time.sleep(0.5)

        # Keep decision history manageable (last 10 decisions)
        if len(decision_history) > 10:
            decision_history = decision_history[-10:]

    logger.info("Game loop finished")


def main():
    """Main entry point."""
    config = load_config()
    log_dir = setup_logging(config)

    # Game config
    game_config = config.get("game", {})
    game_name = game_config.get("name", "2048")
    window_title = game_config.get("window_title", "")

    if not window_title:
        logger.error("No window_title configured. Run window discovery first:")
        logger.error("  uv run python -m utils.window_discovery")
        sys.exit(1)

    # LLM config
    llm_config = config.get("llm", {})
    base_url = llm_config.get("base_url", "")
    model = llm_config.get("model", "")
    api_key = get_api_key(config)

    # MCP config
    mcp_config = config.get("mcp", {})
    mcp_server_url = mcp_config.get("server_url", "http://localhost:8008")

    # Safety config
    max_iterations = config.get("safety", {}).get("max_iterations", 10)
    save_screenshots = config.get("logging", {}).get("save_screenshots", True)

    logger.info(f"Game: {game_name}")
    logger.info(f"Window: {window_title}")
    logger.info(f"Model: {model}")
    logger.info(f"MCP Server: {mcp_server_url}")

    # Load prompts
    try:
        system_prompt = load_system_prompt()
        game_prompt = load_game_prompt(game_name)
    except FileNotFoundError as e:
        logger.error(f"Prompt not found: {e}")
        sys.exit(1)

    # Create clients
    llm_client = LLMClient(
        base_url=base_url,
        api_key=api_key,
        model=model,
        log_dir=log_dir,
    )

    mcp_client = create_mcp_client(mcp_server_url)

    # Find and focus game window, click center to prepare
    logger.info(f"Looking for window: {window_title}")
    if not bring_window_to_front(window_title):
        logger.error(f"Could not find window: {window_title}")
        logger.error("Run window discovery: uv run python -m utils.window_discovery")
        sys.exit(1)

    time.sleep(0.3)
    
    # Click window center to ensure it's ready for input
    click_window_center(window_title)
    logger.info("Clicked window center - ready for game")
    time.sleep(0.3)

    # Start game loop
    try:
        game_loop(
            llm_client=llm_client,
            mcp_client=mcp_client,
            window_title=window_title,
            system_prompt=system_prompt,
            game_prompt=game_prompt,
            max_iterations=max_iterations,
            log_dir=log_dir,
            save_screenshots=save_screenshots,
        )
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    except Exception as e:
        logger.exception(f"Error in game loop: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()

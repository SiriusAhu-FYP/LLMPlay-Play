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


def extract_recent_moves(conversation_history: list[dict]) -> list[str]:
    """Extract recent moves from conversation history for context."""
    moves = []
    for msg in conversation_history:
        if msg.get("role") == "tool":
            content = msg.get("content", "")
            # Parse tool results like {"executed":3,"total":3,"results":["down: OK","left: OK","down: OK"]}
            if "executed" in content and "results" in content:
                try:
                    import json
                    result = json.loads(content)
                    for r in result.get("results", []):
                        if ": OK" in r:
                            moves.append(r.replace(": OK", ""))
                except (json.JSONDecodeError, KeyError):
                    pass
    return moves[-10:]  # Last 10 moves


def build_messages(
    system_prompt: str,
    game_prompt: str,
    image_data: str,
    conversation_history: list[dict],
    iteration: int = 1,
) -> list[dict]:
    """Build messages list for LLM request."""
    messages = [{"role": "system", "content": f"{system_prompt}\n\n{game_prompt}"}]

    # Add conversation history (limit to recent exchanges to save tokens)
    # Keep only the last few assistant+tool pairs
    recent_history = conversation_history[-10:] if conversation_history else []
    messages.extend(recent_history)

    # Build context text
    recent_moves = extract_recent_moves(conversation_history)
    if recent_moves and iteration > 1:
        context = f"Turn {iteration}. Your recent moves: {' → '.join(recent_moves)}. Analyze the result and plan your next moves."
    else:
        context = f"Turn {iteration}. This is the starting state. Analyze and plan your moves."

    # Add current screenshot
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

    # Conversation history for multi-turn
    conversation_history: list[dict] = []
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

        # Build messages with context
        messages = build_messages(
            system_prompt, game_prompt, image_data, conversation_history, iteration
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

            # Add assistant message with tool calls to history
            assistant_msg = {"role": "assistant", "content": response.content}
            if response.tool_calls:
                assistant_msg["tool_calls"] = [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.name, "arguments": json.dumps(tc.arguments)},
                    }
                    for tc in response.tool_calls
                ]
            conversation_history.append(assistant_msg)

            # Execute each tool call
            for tc in response.tool_calls:
                tool_name = tc.name
                tool_args = tc.arguments
                
                # Check for game victory
                if tool_name == "game_victory":
                    logger.info("Game victory declared!")
                    conversation_history.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc.id,
                            "content": "Victory! Game completed.",
                        }
                    )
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

                    # Add tool result to history
                    conversation_history.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc.id,
                            "content": str(result),
                        }
                    )
                except Exception as e:
                    logger.error(f"Tool execution failed: {e}")
                    conversation_history.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc.id,
                            "content": f"Error: {e}",
                        }
                    )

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
                except Exception as e:
                    logger.error(f"Tool execution failed: {e}")
                
                conversation_history.append(
                    {"role": "assistant", "content": response.content}
                )
                time.sleep(0.3)
            else:
                # No direction found at all
                no_tool_count += 1
                logger.warning(f"No direction found in response ({no_tool_count}/3)")

                if no_tool_count >= 3:
                    logger.error("Model failed to provide directions 3 times.")
                    logger.error("Supported models: gpt-4o, gpt-5.2, qwen3-vl-plus, claude-sonnet-4")
                    break

                conversation_history.append(
                    {"role": "assistant", "content": response.content}
                )
                time.sleep(0.5)

        # Keep conversation history manageable
        if len(conversation_history) > 20:
            conversation_history = conversation_history[-20:]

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

"""
LLM streaming client with image compression, tool calling, and logging.
"""

import base64
import io
import json
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

import requests
from PIL import Image
from loguru import logger

# Image processing config
MAX_DIMENSION = 1536
TARGET_QUALITY = 60
RESIZE_FILTER = Image.Resampling.BILINEAR


def compress_image(image_path: str | Path) -> str:
    """Compress and encode image to base64 for LLM input."""
    image_path = Path(image_path)
    if not image_path.exists():
        raise FileNotFoundError(f"Image not found: {image_path}")

    t_start = time.time()

    with Image.open(image_path) as img:
        if img.mode != "RGB":
            img = img.convert("RGB")

        width, height = img.size
        if max(width, height) > MAX_DIMENSION:
            ratio = MAX_DIMENSION / max(width, height)
            new_size = (int(width * ratio), int(height * ratio))
            img = img.resize(new_size, resample=RESIZE_FILTER)

        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=TARGET_QUALITY, optimize=True)
        img_str = base64.b64encode(buffer.getvalue()).decode("utf-8")

        elapsed_ms = (time.time() - t_start) * 1000
        size_kb = len(img_str) / 1024
        logger.debug(f"Image processed: {elapsed_ms:.1f}ms, {size_kb:.1f}KB")

        return f"data:image/jpeg;base64,{img_str}"


def compress_image_bytes(image_bytes: bytes) -> str:
    """Compress image bytes and encode to base64."""
    t_start = time.time()

    with Image.open(io.BytesIO(image_bytes)) as img:
        if img.mode != "RGB":
            img = img.convert("RGB")

        width, height = img.size
        if max(width, height) > MAX_DIMENSION:
            ratio = MAX_DIMENSION / max(width, height)
            new_size = (int(width * ratio), int(height * ratio))
            img = img.resize(new_size, resample=RESIZE_FILTER)

        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=TARGET_QUALITY, optimize=True)
        img_str = base64.b64encode(buffer.getvalue()).decode("utf-8")

        elapsed_ms = (time.time() - t_start) * 1000
        size_kb = len(img_str) / 1024
        logger.debug(f"Image processed: {elapsed_ms:.1f}ms, {size_kb:.1f}KB")

        return f"data:image/jpeg;base64,{img_str}"


@dataclass
class ToolCall:
    """Represents a tool call from LLM."""

    id: str
    name: str
    arguments: dict


@dataclass
class LLMResponse:
    """Structured response from LLM."""

    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    finish_reason: str = ""

    @property
    def has_tool_calls(self) -> bool:
        return len(self.tool_calls) > 0


class LLMClient:
    """Streaming LLM client with tool calling support."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        log_dir: Path | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.log_dir = log_dir

        if log_dir:
            self.log_file = log_dir / "llm_requests.jsonl"
            self.log_file.parent.mkdir(parents=True, exist_ok=True)
        else:
            self.log_file = None

    def _log_request(self, request_data: dict, response: LLMResponse, elapsed: float):
        """Log request and response to JSONL file."""
        if not self.log_file:
            return

        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "model": self.model,
            "elapsed_seconds": round(elapsed, 2),
            "request": {
                "messages": request_data.get("messages", []),
                "tools": request_data.get("tools"),
                "temperature": request_data.get("temperature"),
            },
            "response": {
                "content": response.content,
                "tool_calls": [
                    {"id": tc.id, "name": tc.name, "arguments": tc.arguments}
                    for tc in response.tool_calls
                ],
                "finish_reason": response.finish_reason,
            },
        }

        # Redact base64 images
        for msg in log_entry["request"]["messages"]:
            if isinstance(msg.get("content"), list):
                for item in msg["content"]:
                    if item.get("type") == "image_url":
                        url = item.get("image_url", {}).get("url", "")
                        if url.startswith("data:"):
                            item["image_url"]["url"] = "[base64 image]"

        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")

    def chat_with_tools(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
        temperature: float = 0.5,
        stream_callback: Callable[[str], None] | None = None,
    ) -> LLMResponse:
        """
        Chat completion with tool calling support.

        Args:
            messages: Chat messages (OpenAI format)
            tools: Tool definitions (OpenAI format)
            temperature: Sampling temperature
            stream_callback: Optional callback for streaming text chunks

        Returns:
            LLMResponse with content and/or tool_calls
        """
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "stream": True,
        }

        if tools:
            payload["tools"] = tools

        t_start = time.time()
        response = LLMResponse()

        # Track tool calls being built up from stream
        tool_calls_builder: dict[int, dict] = {}

        try:
            with requests.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=payload,
                stream=True,
                timeout=120,
            ) as http_response:
                if http_response.status_code != 200:
                    error_msg = f"API error: {http_response.status_code} - {http_response.text}"
                    logger.error(error_msg)
                    raise RuntimeError(error_msg)

                for line in http_response.iter_lines():
                    if not line:
                        continue

                    decoded = line.decode("utf-8")
                    if not decoded.startswith("data: "):
                        continue

                    json_str = decoded[6:]
                    if json_str == "[DONE]":
                        break

                    try:
                        chunk = json.loads(json_str)
                        choices = chunk.get("choices", [])
                        if not choices:
                            continue
                        choice = choices[0]
                        delta = choice.get("delta", {})
                        finish_reason = choice.get("finish_reason")

                        if finish_reason:
                            response.finish_reason = finish_reason

                        # Handle text content
                        content = delta.get("content", "")
                        if content:
                            response.content += content
                            if stream_callback:
                                stream_callback(content)

                        # Handle tool calls
                        tool_calls_delta = delta.get("tool_calls", [])
                        for tc_delta in tool_calls_delta:
                            idx = tc_delta.get("index", 0)

                            if idx not in tool_calls_builder:
                                tool_calls_builder[idx] = {
                                    "id": "",
                                    "name": "",
                                    "arguments": "",
                                }

                            tc = tool_calls_builder[idx]

                            if "id" in tc_delta:
                                tc["id"] = tc_delta["id"]

                            if "function" in tc_delta:
                                func = tc_delta["function"]
                                if "name" in func:
                                    tc["name"] = func["name"]
                                if "arguments" in func:
                                    tc["arguments"] += func["arguments"]

                    except json.JSONDecodeError:
                        continue

        except requests.RequestException as e:
            logger.error(f"Request failed: {e}")
            raise

        # Build final tool calls
        for idx in sorted(tool_calls_builder.keys()):
            tc = tool_calls_builder[idx]
            try:
                args = json.loads(tc["arguments"]) if tc["arguments"] else {}
            except json.JSONDecodeError:
                args = {}
                logger.warning(f"Failed to parse tool arguments: {tc['arguments']}")

            response.tool_calls.append(
                ToolCall(id=tc["id"], name=tc["name"], arguments=args)
            )

        elapsed = time.time() - t_start
        logger.info(
            f"LLM response: {len(response.content)} chars, "
            f"{len(response.tool_calls)} tool calls in {elapsed:.2f}s"
        )

        self._log_request(payload, response, elapsed)
        return response

    def chat_stream(
        self,
        messages: list[dict],
        temperature: float = 0.5,
    ) -> LLMResponse:
        """Simple chat without tools (for backward compatibility)."""
        return self.chat_with_tools(messages, tools=None, temperature=temperature)

    def chat(self, messages: list[dict], temperature: float = 0.5) -> str:
        """Non-streaming chat, returns content only."""
        response = self.chat_stream(messages, temperature)
        return response.content

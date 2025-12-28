"""
Parse actions from LLM text output for models that don't support function calling.
"""

import re
from loguru import logger


# Action patterns to match in text - returns a direction, not a tool call
DIRECTION_PATTERNS = [
    # Keywords
    (r"\bup\b", "up"),
    (r"\bdown\b", "down"),
    (r"\bleft\b", "left"),
    (r"\bright\b", "right"),
    # Bold/emphasized
    (r"\*\*up\*\*", "up"),
    (r"\*\*down\*\*", "down"),
    (r"\*\*left\*\*", "left"),
    (r"\*\*right\*\*", "right"),
]


def parse_action_from_text(text: str) -> str | None:
    """
    Parse a single direction from LLM text output.

    Args:
        text: LLM response text

    Returns:
        Direction name ('up', 'down', 'left', 'right') or None
    """
    if not text:
        return None

    text_lower = text.lower()

    for pattern, direction in DIRECTION_PATTERNS:
        if re.search(pattern, text_lower):
            logger.debug(f"Parsed direction '{direction}' from text")
            return direction

    return None


def extract_directions(text: str) -> list[str]:
    """
    Extract all directions from text.

    Args:
        text: LLM response text

    Returns:
        List of directions found, in order
    """
    if not text:
        return []

    text_lower = text.lower()
    directions = []

    for pattern, direction in DIRECTION_PATTERNS:
        for match in re.finditer(pattern, text_lower):
            if direction not in directions:
                directions.append(direction)

    return directions

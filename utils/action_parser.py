"""
Parse actions from LLM text output for models that don't support function calling.
"""

import re
from loguru import logger


# Action patterns to match in text
ACTION_PATTERNS = [
    # Direct function-like calls
    (r"move_up\s*\(\s*\)", "move_up"),
    (r"move_down\s*\(\s*\)", "move_down"),
    (r"move_left\s*\(\s*\)", "move_left"),
    (r"move_right\s*\(\s*\)", "move_right"),
    (r"reset_level\s*\(\s*\)", "reset_level"),
    # Keywords with various formats
    (r"\bmove[_\s]?up\b", "move_up"),
    (r"\bmove[_\s]?down\b", "move_down"),
    (r"\bmove[_\s]?left\b", "move_left"),
    (r"\bmove[_\s]?right\b", "move_right"),
    # Direction words (with word boundaries)
    (r"(?:swipe|slide|go|press)\s+(?:the\s+)?up(?:\s+arrow)?", "move_up"),
    (r"(?:swipe|slide|go|press)\s+(?:the\s+)?down(?:\s+arrow)?", "move_down"),
    (r"(?:swipe|slide|go|press)\s+(?:the\s+)?left(?:\s+arrow)?", "move_left"),
    (r"(?:swipe|slide|go|press)\s+(?:the\s+)?right(?:\s+arrow)?", "move_right"),
    # Bold/emphasized directions (common in markdown)
    (r"\*\*up\*\*", "move_up"),
    (r"\*\*down\*\*", "move_down"),
    (r"\*\*left\*\*", "move_left"),
    (r"\*\*right\*\*", "move_right"),
    # Standalone directions at end or with punctuation
    (r":\s*up[.!]?\s*$", "move_up"),
    (r":\s*down[.!]?\s*$", "move_down"),
    (r":\s*left[.!]?\s*$", "move_left"),
    (r":\s*right[.!]?\s*$", "move_right"),
]


def parse_action_from_text(text: str) -> str | None:
    """
    Parse action from LLM text output.
    
    Args:
        text: LLM response text
        
    Returns:
        Action name (e.g., 'move_up') or None if not found
    """
    if not text:
        return None
    
    text_lower = text.lower()
    
    # Try each pattern
    for pattern, action in ACTION_PATTERNS:
        if re.search(pattern, text_lower, re.IGNORECASE):
            logger.debug(f"Parsed action '{action}' from text")
            return action
    
    return None


def extract_all_actions(text: str) -> list[str]:
    """
    Extract all mentioned actions from text.
    
    Args:
        text: LLM response text
        
    Returns:
        List of action names found
    """
    if not text:
        return []
    
    text_lower = text.lower()
    actions = []
    
    for pattern, action in ACTION_PATTERNS:
        if re.search(pattern, text_lower, re.IGNORECASE):
            if action not in actions:
                actions.append(action)
    
    return actions

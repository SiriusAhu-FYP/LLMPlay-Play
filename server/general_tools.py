"""
General MCP tools for keyboard and mouse control.
"""

import time
from pynput.keyboard import Key, Controller as KeyboardController
from pynput.mouse import Button, Controller as MouseController
from loguru import logger

# Controllers (lazy init)
_keyboard: KeyboardController | None = None
_mouse: MouseController | None = None


def get_keyboard() -> KeyboardController:
    """Get keyboard controller singleton."""
    global _keyboard
    if _keyboard is None:
        _keyboard = KeyboardController()
    return _keyboard


def get_mouse() -> MouseController:
    """Get mouse controller singleton."""
    global _mouse
    if _mouse is None:
        _mouse = MouseController()
    return _mouse


# Key mapping for special keys
KEY_MAP = {
    "up": Key.up,
    "down": Key.down,
    "left": Key.left,
    "right": Key.right,
    "enter": Key.enter,
    "space": Key.space,
    "escape": Key.esc,
    "esc": Key.esc,
    "tab": Key.tab,
    "backspace": Key.backspace,
    "delete": Key.delete,
    "home": Key.home,
    "end": Key.end,
    "pageup": Key.page_up,
    "pagedown": Key.page_down,
    "ctrl": Key.ctrl,
    "alt": Key.alt,
    "shift": Key.shift,
}


def press_key(key: str) -> str:
    """
    Press and release a key.
    
    Args:
        key: Key name (e.g., 'up', 'down', 'a', 'enter')
        
    Returns:
        Result message
    """
    kb = get_keyboard()
    
    # Map special keys
    key_lower = key.lower()
    actual_key = KEY_MAP.get(key_lower, key_lower)
    
    try:
        kb.press(actual_key)
        kb.release(actual_key)
        logger.debug(f"Key pressed: {key}")
        return f"Pressed key: {key}"
    except Exception as e:
        logger.error(f"Failed to press key {key}: {e}")
        return f"Error: {e}"


def press_keys(keys: list[str], delay: float = 0.05) -> str:
    """
    Press multiple keys in sequence.
    
    Args:
        keys: List of key names
        delay: Delay between keys in seconds
        
    Returns:
        Result message
    """
    results = []
    for key in keys:
        result = press_key(key)
        results.append(result)
        if delay > 0:
            time.sleep(delay)
    
    return f"Pressed {len(keys)} keys"


def hold_key(key: str, duration: float = 0.1) -> str:
    """
    Hold a key for a duration.
    
    Args:
        key: Key name
        duration: Hold duration in seconds
        
    Returns:
        Result message
    """
    kb = get_keyboard()
    
    key_lower = key.lower()
    actual_key = KEY_MAP.get(key_lower, key_lower)
    
    try:
        kb.press(actual_key)
        time.sleep(duration)
        kb.release(actual_key)
        logger.debug(f"Key held: {key} for {duration}s")
        return f"Held key: {key} for {duration}s"
    except Exception as e:
        logger.error(f"Failed to hold key {key}: {e}")
        return f"Error: {e}"


def mouse_click(x: int, y: int, button: str = "left") -> str:
    """
    Click mouse at position.
    
    Args:
        x: X coordinate
        y: Y coordinate
        button: 'left', 'right', or 'middle'
        
    Returns:
        Result message
    """
    mouse = get_mouse()
    
    button_map = {
        "left": Button.left,
        "right": Button.right,
        "middle": Button.middle,
    }
    
    btn = button_map.get(button.lower(), Button.left)
    
    try:
        mouse.position = (x, y)
        mouse.click(btn)
        logger.debug(f"Mouse clicked at ({x}, {y})")
        return f"Clicked at ({x}, {y})"
    except Exception as e:
        logger.error(f"Failed to click at ({x}, {y}): {e}")
        return f"Error: {e}"


def mouse_move(x: int, y: int) -> str:
    """
    Move mouse to position.
    
    Args:
        x: X coordinate
        y: Y coordinate
        
    Returns:
        Result message
    """
    mouse = get_mouse()
    
    try:
        mouse.position = (x, y)
        logger.debug(f"Mouse moved to ({x}, {y})")
        return f"Moved to ({x}, {y})"
    except Exception as e:
        logger.error(f"Failed to move mouse: {e}")
        return f"Error: {e}"


def wait(seconds: float) -> str:
    """
    Wait for specified duration.
    
    Args:
        seconds: Duration to wait
        
    Returns:
        Result message
    """
    time.sleep(seconds)
    return f"Waited {seconds}s"

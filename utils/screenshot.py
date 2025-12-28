"""
Screenshot capture module for game windows.
"""

import io
import time
from pathlib import Path

import mss
import mss.tools
from loguru import logger

try:
    import win32gui
    import win32con
    HAS_WIN32 = True
except ImportError:
    HAS_WIN32 = False

try:
    from pynput.mouse import Button, Controller as MouseController
    HAS_PYNPUT = True
except ImportError:
    HAS_PYNPUT = False


def get_window_rect(title: str) -> tuple[int, int, int, int] | None:
    """
    Get window rectangle by title (Windows only).
    
    Args:
        title: Window title to search for
        
    Returns:
        Tuple of (left, top, right, bottom) or None if not found
    """
    if not HAS_WIN32:
        logger.warning("win32gui not available, cannot get window rect")
        return None
    
    def callback(hwnd, results):
        if win32gui.IsWindowVisible(hwnd):
            window_text = win32gui.GetWindowText(hwnd)
            if title.lower() in window_text.lower():
                results.append(hwnd)
    
    windows = []
    win32gui.EnumWindows(callback, windows)
    
    if not windows:
        return None
    
    hwnd = windows[0]
    rect = win32gui.GetWindowRect(hwnd)
    return rect


def bring_window_to_front(title: str) -> bool:
    """
    Bring window to foreground (Windows only).
    
    Args:
        title: Window title to search for
        
    Returns:
        True if successful, False otherwise
    """
    if not HAS_WIN32:
        logger.warning("win32gui not available")
        return False
    
    def callback(hwnd, results):
        if win32gui.IsWindowVisible(hwnd):
            window_text = win32gui.GetWindowText(hwnd)
            if title.lower() in window_text.lower():
                results.append(hwnd)
    
    windows = []
    win32gui.EnumWindows(callback, windows)
    
    if not windows:
        logger.warning(f"Window not found: {title}")
        return False
    
    hwnd = windows[0]
    try:
        win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        win32gui.SetForegroundWindow(hwnd)
        time.sleep(0.1)  # Brief pause for window to come to front
        logger.info(f"Window brought to front: {title}")
        return True
    except Exception as e:
        logger.error(f"Failed to bring window to front: {e}")
        return False


def click_window_center(title: str) -> bool:
    """
    Click at the center of a window.
    
    Args:
        title: Window title to click
        
    Returns:
        True if successful, False otherwise
    """
    if not HAS_PYNPUT:
        logger.warning("pynput not available for clicking")
        return False
    
    rect = get_window_rect(title)
    if rect is None:
        logger.warning(f"Window not found for clicking: {title}")
        return False
    
    left, top, right, bottom = rect
    center_x = (left + right) // 2
    center_y = (top + bottom) // 2
    
    try:
        mouse = MouseController()
        mouse.position = (center_x, center_y)
        time.sleep(0.05)
        mouse.click(Button.left)
        logger.debug(f"Clicked window center at ({center_x}, {center_y})")
        return True
    except Exception as e:
        logger.error(f"Failed to click window center: {e}")
        return False


def focus_and_click(title: str) -> bool:
    """
    Bring window to front and click its center.
    Use this to ensure the game window is ready for input.
    
    Args:
        title: Window title
        
    Returns:
        True if successful, False otherwise
    """
    if not bring_window_to_front(title):
        return False
    time.sleep(0.1)
    return click_window_center(title)


def capture_window(title: str) -> bytes | None:
    """
    Capture screenshot of a specific window.
    
    Args:
        title: Window title to capture
        
    Returns:
        PNG image bytes or None if failed
    """
    rect = get_window_rect(title)
    if rect is None:
        logger.error(f"Window not found: {title}")
        return None
    
    left, top, right, bottom = rect
    
    # Capture the region
    with mss.mss() as sct:
        monitor = {
            "left": left,
            "top": top,
            "width": right - left,
            "height": bottom - top,
        }
        
        try:
            screenshot = sct.grab(monitor)
            return mss.tools.to_png(screenshot.rgb, screenshot.size)
        except Exception as e:
            logger.error(f"Screenshot failed: {e}")
            return None


def capture_screen() -> bytes:
    """
    Capture full screen screenshot.
    
    Returns:
        PNG image bytes
    """
    with mss.mss() as sct:
        monitor = sct.monitors[1]  # Primary monitor
        screenshot = sct.grab(monitor)
        return mss.tools.to_png(screenshot.rgb, screenshot.size)


def save_screenshot(image_bytes: bytes, path: Path) -> Path:
    """
    Save screenshot bytes to file.
    
    Args:
        image_bytes: PNG image bytes
        path: Output file path
        
    Returns:
        The saved file path
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(path, "wb") as f:
        f.write(image_bytes)
    
    logger.debug(f"Screenshot saved: {path}")
    return path

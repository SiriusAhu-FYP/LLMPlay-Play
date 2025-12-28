"""
Window discovery utility for finding game windows.
"""

import sys
from loguru import logger

try:
    import win32gui
    HAS_WIN32 = True
except ImportError:
    HAS_WIN32 = False


def list_windows(filter_text: str | None = None) -> list[dict]:
    """
    List all visible windows.
    
    Args:
        filter_text: Optional text to filter window titles
        
    Returns:
        List of window info dicts with 'hwnd' and 'title' keys
    """
    if not HAS_WIN32:
        logger.error("win32gui not available (Windows only)")
        return []
    
    windows = []
    
    def callback(hwnd, _):
        if win32gui.IsWindowVisible(hwnd):
            title = win32gui.GetWindowText(hwnd)
            if title:  # Skip windows with no title
                if filter_text is None or filter_text.lower() in title.lower():
                    windows.append({
                        "hwnd": hwnd,
                        "title": title,
                    })
    
    win32gui.EnumWindows(callback, None)
    return windows


def find_window(title: str) -> int | None:
    """
    Find window handle by title.
    
    Args:
        title: Window title to search for (case-insensitive partial match)
        
    Returns:
        Window handle or None if not found
    """
    windows = list_windows(title)
    if windows:
        return windows[0]["hwnd"]
    return None


def print_windows(filter_text: str | None = None):
    """Print all visible windows to console."""
    windows = list_windows(filter_text)
    
    if not windows:
        print("No windows found.")
        return
    
    print(f"\nFound {len(windows)} window(s):\n")
    print("-" * 80)
    
    for w in windows:
        print(f"HWND: {w['hwnd']:10} | {w['title']}")
    
    print("-" * 80)


def main():
    """CLI entry point for window discovery."""
    filter_text = sys.argv[1] if len(sys.argv) > 1 else None
    
    if filter_text:
        print(f"Filtering windows containing: '{filter_text}'")
    
    print_windows(filter_text)


if __name__ == "__main__":
    main()

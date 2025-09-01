import platform
import subprocess
import sys
import time

import pyautogui

try:
    import pygetwindow as gw
except (ImportError, NotImplementedError):
    gw = None


def activate_window(title: str):
    """
    Bring a window with a given title to the foreground,
    cross-platform.
    Returns (x, y, width, height) of the window.
    """
    system = platform.system()

    if system == "Windows":
        if not gw:
            raise RuntimeError(
                "pygetwindow is required on Windows. Install with: pip install pygetwindow"
            )
        wins = gw.getWindowsWithTitle(title)
        if not wins:
            raise RuntimeError(f"No window found with title: {title}")
        win = wins[0]
        win.activate()
        return win.left, win.top, win.width, win.height

    elif system == "Darwin":  # macOS
        # Try pygetwindow first
        if gw:
            wins = gw.getWindowsWithTitle(title)
            if wins:
                win = wins[0]
                win.activate()
                return win.left, win.top, win.width, win.height

        # Fallback: AppleScript to bring window forward
        script = f"""
        tell application "System Events"
            set frontmost of (first process whose name contains "{title}") to true
        end tell
        """
        subprocess.run(["osascript", "-e", script])
        # For fallback, we'll need to get screen size as approximation
        screen_width, screen_height = pyautogui.size()
        return 0, 0, screen_width, screen_height

    elif system == "Linux":
        # Requires xdotool
        try:
            # Search for window
            result = (
                subprocess.check_output(["xdotool", "search", "--name", title])
                .decode()
                .splitlines()
            )
            if not result:
                raise RuntimeError(f"No window found with title: {title}")
            win_id = result[0]

            # Activate it
            subprocess.run(["xdotool", "windowactivate", win_id])
            time.sleep(0.2)

            # Get geometry
            geom = subprocess.check_output(
                ["xdotool", "getwindowgeometry", win_id]
            ).decode()
            x, y, width, height = 0, 0, 0, 0
            for line in geom.splitlines():
                if "Position:" in line:
                    pos = line.split()[1]
                    x, y = map(int, pos.split(","))
                elif "Geometry:" in line:
                    size = line.split()[1]
                    width, height = map(int, size.split("x"))
            return x, y, width, height
        except FileNotFoundError:
            raise RuntimeError(
                "xdotool is required on Linux. Install with: sudo apt install xdotool"
            )

    else:
        raise RuntimeError(f"Unsupported OS: {system}")


def click_in_window(window_title: str, rel_x: float, rel_y: float):
    """
    Click at relative coordinates within a window.

    Args:
        window_title: Title of the window to click in
        rel_x: X coordinate as percentage (0-100, supports decimals)
        rel_y: Y coordinate as percentage (0-100, supports decimals)
    """
    # Validate input ranges
    if not (0 <= rel_x <= 100):
        raise ValueError(f"rel_x must be between 0 and 100, got {rel_x}")
    if not (0 <= rel_y <= 100):
        raise ValueError(f"rel_y must be between 0 and 100, got {rel_y}")

    # Get window position and size
    abs_x, abs_y, width, height = activate_window(window_title)
    time.sleep(0.5)  # wait for focus

    # Convert percentage to actual pixels
    pixel_x = abs_x + int((rel_x / 100.0) * width)
    pixel_y = abs_y + int((rel_y / 100.0) * height)

    # Move and click
    pyautogui.moveTo(pixel_x, pixel_y)
    time.sleep(0.2)  # brief pause before click
    pyautogui.mouseDown(button="left")
    time.sleep(0.3)
    pyautogui.mouseUp(button="left")

    print(
        f"Clicked at ({rel_x}%, {rel_y}%) = pixel ({pixel_x}, {pixel_y}) in window '{window_title}' (size: {width}x{height})"
    )


if __name__ == "__main__":
    # Example: clicks at relative positions within the window
    # 50, 25 = center horizontally, 25% down from top
    click_in_window("Miscrits", 50.0, 10.0)

    # 80, 90 = 80% to the right, 90% down from top
    # click_in_window("Miscrits", 80.0, 90.0)

    # Supports decimals: 33.5% horizontally, 66.7% vertically
    # click_in_window("Miscrits", 33.5, 66.7)

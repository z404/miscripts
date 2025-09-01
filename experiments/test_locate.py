#!/usr/bin/env python3
"""
Script to take a screenshot of a specific window and locate images from the locate_images folder.
Uses OpenCV for image matching, PyAutoGUI for screenshots, and pygetwindow for window management.
"""

import os
import platform
import subprocess
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import pyautogui

try:
    import pygetwindow as gw
except (ImportError, NotImplementedError):
    gw = None


def find_window_by_name(window_name):
    """Find a window by its title (partial match) - cross-platform."""
    system = platform.system()

    if system == "Windows":
        if not gw:
            raise RuntimeError(
                "pygetwindow is required on Windows. Install with: pip install pygetwindow"
            )
        windows = gw.getWindowsWithTitle(window_name)
        if not windows:
            print(f"No window found with title containing: '{window_name}'")
            return None
        window = windows[0]
        print(
            f"Found window: '{window.title}' at ({window.left}, {window.top}) size: {window.width}x{window.height}"
        )
        return {
            "left": window.left,
            "top": window.top,
            "width": window.width,
            "height": window.height,
            "title": window.title,
            "activate": window.activate,
            "isMinimized": window.isMinimized,
            "restore": window.restore,
        }

    elif system == "Darwin":  # macOS
        # Try pygetwindow first
        if gw:
            windows = gw.getWindowsWithTitle(window_name)
            if windows:
                window = windows[0]
                print(
                    f"Found window: '{window.title}' at ({window.left}, {window.top}) size: {window.width}x{window.height}"
                )
                return {
                    "left": window.left,
                    "top": window.top,
                    "width": window.width,
                    "height": window.height,
                    "title": window.title,
                    "activate": window.activate,
                    "isMinimized": window.isMinimized,
                    "restore": window.restore,
                }

        # Fallback for macOS without pygetwindow
        print(f"Attempting to find window with title containing: '{window_name}'")
        screen_width, screen_height = pyautogui.size()
        return {
            "left": 0,
            "top": 0,
            "width": screen_width,
            "height": screen_height,
            "title": window_name,
            "activate": lambda: None,
            "isMinimized": False,
            "restore": lambda: None,
        }

    elif system == "Linux":
        # Use xdotool for Linux
        try:
            # Search for window
            result = (
                subprocess.check_output(["xdotool", "search", "--name", window_name])
                .decode()
                .splitlines()
            )
            if not result:
                print(f"No window found with title containing: '{window_name}'")
                return None
            win_id = result[0]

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

            print(f"Found window: '{window_name}' at ({x}, {y}) size: {width}x{height}")

            def activate_func():
                subprocess.run(["xdotool", "windowactivate", win_id])

            def restore_func():
                subprocess.run(["xdotool", "windowmap", win_id])

            return {
                "left": x,
                "top": y,
                "width": width,
                "height": height,
                "title": window_name,
                "activate": activate_func,
                "isMinimized": False,  # xdotool doesn't easily detect this
                "restore": restore_func,
            }

        except subprocess.CalledProcessError:
            print(f"No window found with title containing: '{window_name}'")
            return None
        except FileNotFoundError:
            raise RuntimeError(
                "xdotool is required on Linux. Install with: sudo apt install xdotool"
            )
    else:
        raise RuntimeError(f"Unsupported OS: {system}")


def capture_window_screenshot(window):
    """Capture screenshot of a specific window."""
    try:
        # Bring window to front
        if window["isMinimized"]:
            window["restore"]()
        window["activate"]()

        # Give it a moment to come to front
        time.sleep(0.5)

        # Take screenshot of the window region
        screenshot = pyautogui.screenshot(
            region=(window["left"], window["top"], window["width"], window["height"])
        )

        # Convert PIL image to OpenCV format
        screenshot_cv = cv2.cvtColor(np.array(screenshot), cv2.COLOR_RGB2BGR)

        return screenshot_cv
    except Exception as e:
        print(f"Error capturing window screenshot: {e}")
        return None


def locate_image_in_screenshot(screenshot, template_path, threshold=0.8):
    """
    Locate a template image in the screenshot using OpenCV template matching.

    Args:
        screenshot: OpenCV image (BGR format)
        template_path: Path to the template image
        threshold: Matching threshold (0.0 to 1.0)

    Returns:
        List of tuples containing (x, y, confidence) for matches
    """
    try:
        # Load template image
        template = cv2.imread(str(template_path))
        if template is None:
            print(f"Could not load template image: {template_path}")
            return []

        # Convert both images to grayscale for better matching
        screenshot_gray = cv2.cvtColor(screenshot, cv2.COLOR_BGR2GRAY)
        template_gray = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)

        # Perform template matching
        result = cv2.matchTemplate(screenshot_gray, template_gray, cv2.TM_CCOEFF_NORMED)

        # Find locations where matching exceeds threshold
        locations = np.where(result >= threshold)
        matches = []

        # Get template dimensions
        template_height, template_width = template_gray.shape

        # Convert locations to list of coordinates with confidence
        for pt in zip(*locations[::-1]):  # Switch x and y coordinates
            confidence = result[pt[1], pt[0]]
            matches.append((pt[0], pt[1], confidence))

        # Remove duplicate matches that are too close to each other
        filtered_matches = []
        for match in matches:
            x, y, conf = match
            is_duplicate = False
            for existing in filtered_matches:
                ex, ey, _ = existing
                # If matches are within template size, consider them duplicates
                if (
                    abs(x - ex) < template_width // 2
                    and abs(y - ey) < template_height // 2
                ):
                    is_duplicate = True
                    break
            if not is_duplicate:
                filtered_matches.append(match)

        return filtered_matches

    except Exception as e:
        print(f"Error locating image {template_path}: {e}")
        return []


def main():
    """Main function to run the image location script."""
    if len(sys.argv) != 2:
        print("Usage: python test_locate.py <window_name>")
        print("Example: python test_locate.py 'Firefox'")
        return

    window_name = sys.argv[1]

    # Find the window
    window = find_window_by_name(window_name)
    if not window:
        return

    # Capture screenshot of the window
    print("Capturing window screenshot...")
    screenshot = capture_window_screenshot(window)
    if screenshot is None:
        return

    # Get the locate_images directory
    script_dir = Path(__file__).parent
    locate_images_dir = script_dir / "locate_images"

    if not locate_images_dir.exists():
        print(f"locate_images directory not found: {locate_images_dir}")
        return

    # Get all image files in the locate_images directory
    image_extensions = [".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".tif"]
    template_files = []

    for ext in image_extensions:
        template_files.extend(locate_images_dir.glob(f"*{ext}"))
        template_files.extend(locate_images_dir.glob(f"*{ext.upper()}"))

    if not template_files:
        print(f"No image files found in {locate_images_dir}")
        return

    print(f"\nSearching for {len(template_files)} template images...")

    # Process each template image
    total_matches = 0
    for template_path in template_files:
        print(f"\nLooking for: {template_path.name}")
        matches = locate_image_in_screenshot(screenshot, template_path, threshold=0.8)

        if matches:
            print(f"✓ Found {len(matches)} match(es):")
            for i, (x, y, confidence) in enumerate(matches, 1):
                print(f"  Match {i}: ({x}, {y}) with confidence {confidence:.3f}")
            total_matches += len(matches)
        else:
            print("✗ Not found")

    print(f"\nTotal matches found: {total_matches}")

    # Optionally save the screenshot for debugging
    save_screenshot = input("\nSave screenshot for debugging? (y/n): ").lower().strip()
    if save_screenshot == "y":
        screenshot_path = script_dir / "debug_screenshot.png"
        cv2.imwrite(str(screenshot_path), screenshot)
        print(f"Screenshot saved to: {screenshot_path}")


if __name__ == "__main__":
    main()

"""Render one HTML design to a PNG screenshot with headless Chromium.

This is the naive HTML + CSS workflow: the page is opened in a browser and
captured with Playwright. Run with the benchmark command documented in
benchmarks/README.md.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from playwright.sync_api import sync_playwright


def find_browser_executable() -> str | None:
    """Locate an installed Chromium build, preferring PLAYWRIGHT_CHROMIUM_EXECUTABLE."""
    configured = os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE")
    if configured:
        return configured
    root = Path(os.environ.get("LOCALAPPDATA", "")) / "ms-playwright"
    candidates = sorted(
        root.glob("chromium-*/chrome-win64/chrome.exe"),
        key=lambda path: (
            int(path.parent.parent.name.split("-")[-1])
            if path.parent.parent.name.split("-")[-1].isdigit()
            else -1
        ),
        reverse=True,
    )
    candidates += sorted(
        root.glob(
            "chromium_headless_shell-*/chrome-headless-shell-win64/chrome-headless-shell.exe"
        )
    )
    return str(candidates[0]) if candidates else None


def render_html(html_path: Path, output_path: Path, width: int, height: int) -> None:
    """Open an HTML file in headless Chromium and screenshot the viewport."""
    html_path = html_path.resolve()
    output_path = output_path.resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    executable = find_browser_executable()
    with sync_playwright() as playwright:
        launch_kwargs = {"headless": True}
        if executable:
            launch_kwargs["executable_path"] = executable
        browser = playwright.chromium.launch(**launch_kwargs)
        try:
            page = browser.new_page(
                viewport={"width": width, "height": height}, device_scale_factor=1
            )
            page.goto(html_path.as_uri(), wait_until="load")
            page.evaluate("document.fonts.ready")
            page.screenshot(path=str(output_path), type="png")
        finally:
            browser.close()


def main() -> None:
    """Parse CLI arguments and render the HTML page to PNG."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--width", type=int, required=True)
    parser.add_argument("--height", type=int, required=True)
    args = parser.parse_args()
    render_html(args.html, args.output, args.width, args.height)


if __name__ == "__main__":
    main()

"""Run tools/export_leaderboard.js on the real PolyTrack page in headless Chromium.

Requires `pip install playwright` and `playwright install chromium` (or pass
--chromium with an existing Chrome/Chromium binary). Without Playwright, paste
the JavaScript file into the browser console on the game page instead.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from playwright.sync_api import sync_playwright

GAME_URL = "https://app-polytrack.kodub.com/0.6.3/"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--script", type=Path, default=Path(__file__).with_name("export_leaderboard.js"))
    parser.add_argument("--output", type=Path, default=Path("runs/leaderboard"))
    parser.add_argument("--chromium", help="path to a Chrome/Chromium executable")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=args.chromium)
        page = browser.new_page(accept_downloads=True)
        page.on("console", lambda message: print(message.text) if "PolyBot" in message.text else None)
        page.goto(GAME_URL, wait_until="domcontentloaded", timeout=60_000)
        with page.expect_download(timeout=600_000) as download:
            page.evaluate(args.script.read_text(encoding="utf-8"))
        target = args.output / download.value.suggested_filename
        download.value.save_as(target)
        browser.close()
    print(f"Saved {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

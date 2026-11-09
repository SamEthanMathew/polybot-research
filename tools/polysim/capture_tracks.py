"""Capture the simulation-worker messages that load official tracks.

The worker needs track-part geometry, the car collision shape and per-track
terrain vertices that the game's main thread generates. This loads the real
game in headless Chromium, records what the main thread posts to the
simulation worker, and saves the non-realtime ``Init`` message plus one
``CreateCar`` message per track under the gitignored cache.

A fresh browser profile starts in Summer 1; "Next Track" then advances through
the official tracks in order (Summer 1-7, Winter 1-5, Desert 1-5). Cached files are never overwritten:
new tracks are written, existing ones are compared, and a differing capture is kept beside them as
*.recaptured.json. Requires Playwright (see docs/leaderboard-data.md).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

GAME_URL = "https://app-polytrack.kodub.com/{version}/"
OFFICIAL_ORDER = [*(f"summer-{i}" for i in range(1, 8)), *(f"winter-{i}" for i in range(1, 6)),
                  *(f"desert-{i}" for i in range(1, 6))]

# Wrap Worker before the game loads; serialise Float32Arrays as base64.
INIT_SCRIPT = r"""
(() => {
  window.__simMsgs = [];
  const enc = (v) => {
    if (v instanceof Float32Array) {
      const u = new Uint8Array(v.buffer, v.byteOffset, v.byteLength); let s = '';
      for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000));
      return {__f32: btoa(s)};
    }
    if (ArrayBuffer.isView(v)) return {__view: v.constructor.name, data: Array.from(v)};
    if (Array.isArray(v)) return v.map(enc);
    if (v && typeof v === 'object') { const o = {}; for (const k of Object.keys(v)) o[k] = enc(v[k]); return o; }
    return v;
  };
  const W = window.Worker;
  window.Worker = function (url, opts) {
    const w = new W(url, opts);
    if (String(url).includes('simulation_worker')) {
      const pm = w.postMessage.bind(w);
      w.postMessage = (m, ...rest) => { window.__simMsgs.push(enc(m)); return pm(m, ...rest); };
    }
    return w;
  };
  window.Worker.prototype = W.prototype;
})();
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", default="0.6.3")
    parser.add_argument("--cache", type=Path, default=Path(".cache/polytrack"))
    parser.add_argument("--tracks", type=int, default=5, help="number of official tracks to capture from Summer 1")
    parser.add_argument("--chromium", help="path to a Chrome/Chromium executable")
    args = parser.parse_args()
    out = args.cache / args.version / "tracks"
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            headless=True, executable_path=args.chromium,
            args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader"],
        )
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        page.add_init_script(INIT_SCRIPT)
        page.goto(GAME_URL.format(version=args.version), wait_until="load", timeout=90_000)
        page.wait_for_timeout(6000)
        page.locator("button", has_text="Ok").first.click()  # hardware-acceleration notice
        page.wait_for_timeout(3000)
        for _ in range(args.tracks - 1):
            page.locator("button", has_text="Next Track").first.click()
            page.wait_for_timeout(3000)
        messages = page.evaluate("window.__simMsgs")
        browser.close()
    inits = [m for m in messages if m.get("messageType") == 0 and m.get("isRealtime") is False]
    cars = [m for m in messages if m.get("messageType") == 3]
    if not inits or len(cars) < args.tracks:
        raise SystemExit(f"capture incomplete: {len(inits)} init, {len(cars)} tracks")
    # Never overwrite cached files (their hashes are in result provenance): write new ones, compare existing ones.
    mismatches = 0
    named = zip(OFFICIAL_ORDER, cars[: args.tracks], strict=False)
    for path, message in [(out.parent / "init.json", inits[0]), *((out / f"{name}.json", m) for name, m in named)]:
        if path.exists():
            same = json.loads(path.read_text(encoding="utf-8")) == message
            mismatches += not same
            print(f"{path.name}: cached, {'identical' if same else 'DIFFERENT (kept cached copy)'}")
            if not same:
                path.with_suffix(".recaptured.json").write_text(json.dumps(message), encoding="utf-8")
        else:
            path.write_text(json.dumps(message), encoding="utf-8")
            print(f"{path.name}: new, trackData {len(message.get('trackData', ''))} chars")
    return 1 if mismatches else 0


if __name__ == "__main__":
    raise SystemExit(main())

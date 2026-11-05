"""Replay a verified lap in the real browser game through the PolyBot bridge.

CLAUDE.md §5 requires headline lap times to be replayed in the real browser game, not only in the
headless simulator. This tool does that with the repository's own bridge mod (``pml-mod/``):

1. serves ``pml-mod/`` on a loopback HTTP port and loads it into the PolyModLoader web build in
   headless Chromium (Mods → Add → Import → Load → Apply);
2. enters the requested official track and waits for the bridge to connect to a loopback WebSocket;
3. sends ``hello`` / ``reset`` and steps the lap's exact per-tick controls with ``action_sequence``
   (250 ticks per request) through the game's own simulation worker;
4. records the bridge's finish tick, the finish screenshot (game timer), and writes a JSON report.

Left+right held together cannot be expressed as one bridge steering value; it is sent as no steering.
Run ``--check-lr`` evidence first (the report records how many ticks were remapped); for the Summer 5
laps this was verified in the headless simulator to give an identical finish tick and game Verify.

Nothing is submitted anywhere: the bridge blocks leaderboard, profile and verification submissions.

Usage:
  .venv/bin/python tools/inbrowser_replay.py \
      --result runs/research/summer-5/phase3/study/m1-c128-seed3.json \
      --track "Summer 5" --out runs/research/summer-5/inbrowser/m1-c128-seed3
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import json
import os
import subprocess
import sys
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from polybot.leaderboard import decode_recording  # noqa: E402
from polybot.transport import WebSocketServerTransport  # noqa: E402

PML_URL = "https://web.polymodloader.com/"
CHROME_ARGS = [
    "--headless=new", "--ignore-gpu-blocklist", "--enable-gpu", "--use-gl=angle", "--use-angle=gl-egl",
    "--autoplay-policy=no-user-gesture-required",
    # The loader page (https) loads the mod and opens the bridge socket on 127.0.0.1.
    "--disable-features=PrivateNetworkAccessSendPreflights,PrivateNetworkAccessRespectPreflightResults,"
    "BlockInsecurePrivateNetworkRequests,LocalNetworkAccessChecks",
]
EGL_ENV = {"__EGL_VENDOR_LIBRARY_FILENAMES": "/usr/share/glvnd/egl_vendor.d/10_nvidia.json"}


class _CorsHandler(SimpleHTTPRequestHandler):
    def end_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args) -> None:  # quiet
        pass


def serve_mod(port: int) -> ThreadingHTTPServer:
    handler = functools.partial(_CorsHandler, directory=str(ROOT / "pml-mod"))
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    Thread(target=server.serve_forever, daemon=True).start()
    return server


def lap_actions(recording: str, frames: int) -> tuple[list[list[int]], int]:
    """Per-tick bridge actions ``[steer, throttle, brake]``; left+right → 0 (returns remapped count)."""
    controls = decode_recording(recording).controls(frames)
    actions, both = [], 0
    for up, right, down, left, _reset in controls.tolist():
        if right and left:
            both += 1
        steer = 0 if right == left else (1 if right else -1)
        actions.append([steer, up, down])
    return actions, both


def buttons(page):
    return page.evaluate(
        "[...document.querySelectorAll('button')].map(b=>{const r=b.getBoundingClientRect();"
        "return [b.innerText.trim(), r.x+r.width/2, r.y+r.height/2, r.width]}).filter(x=>x[3]>0)")


def click(page, label: str, *, exact: bool = True, timeout_s: float = 20.0) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        for text, x, y, _w in buttons(page):
            first = text.split("\n")[0].strip().lower()
            if (first == label.lower()) if exact else (label.lower() in text.lower()):
                page.mouse.click(x, y)
                time.sleep(1.0)
                return
        time.sleep(0.5)
    raise RuntimeError(f"button {label!r} not found; visible: {[b[0] for b in buttons(page)]}")


def install_mod(page, mod_url: str, shots: Path) -> None:
    click(page, "Exit")
    click(page, "Back")
    click(page, "Mods")
    click(page, "Add")
    page.locator("input[type=text]").nth(1).fill(mod_url)
    click(page, "Import")
    time.sleep(3)
    page.screenshot(path=str(shots / "mods-imported.png"))
    click(page, "PolyBot", exact=False)
    click(page, "Load")
    time.sleep(2)
    page.screenshot(path=str(shots / "mods-loaded.png"))
    click(page, "Apply")
    time.sleep(10)


def enter_track(page, track: str) -> None:
    for label in ("Exit", "Back"):
        try:
            click(page, label, timeout_s=5)
        except RuntimeError:
            pass
    click(page, "Play")
    click(page, track, exact=False)
    time.sleep(3)
    click(page, "Play")  # track page → race
    time.sleep(5)


def git_commit() -> str:
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--result", required=True, help="search result JSON (final_recording, final_frames)")
    parser.add_argument("--track", default="Summer 5")
    parser.add_argument("--out", required=True)
    parser.add_argument("--mod-port", type=int, default=8801)
    parser.add_argument("--bridge-port", type=int, default=8765)
    parser.add_argument("--chrome",
                        default=str(Path.home() / ".cache/ms-playwright/chromium-1234/chrome-linux64/chrome"))
    args = parser.parse_args(argv)

    from playwright.sync_api import sync_playwright

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    result = json.loads(Path(args.result).read_text())
    frames = int(result["final_frames"])
    actions, both = lap_actions(result["final_recording"], frames)
    mod_version = json.loads((ROOT / "pml-mod/manifest.json").read_text())["latest"]["0.6.3"]
    mod_hash = hashlib.sha256((ROOT / f"pml-mod/{mod_version}/main.mod.js").read_bytes()).hexdigest()

    server = serve_mod(args.mod_port)
    transport = WebSocketServerTransport(port=args.bridge_port, connect_timeout_s=120, request_timeout_s=60,
                                         max_message_bytes=20_000_000)
    transport.start()
    console: list[str] = []
    report: dict[str, object] = {
        "schema": "polybot.inbrowser-replay.v1", "result_file": args.result, "track": args.track,
        "headless_frames": frames, "lr_ticks_remapped": both, "bridge_mod_version": mod_version,
        "bridge_mod_sha256": mod_hash, "commit": git_commit(), "loader": PML_URL,
    }
    seq = 0

    def request(op: str, params: dict) -> dict:
        nonlocal seq
        seq += 1
        reply = transport.request({"protocol": "polybot.sim", "v": 2, "id": seq, "op": op, "params": params})
        if not reply.get("ok"):
            raise RuntimeError(f"{op} failed: {reply.get('error')}")
        return reply["result"]

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=args.chrome, args=CHROME_ARGS,
                                    env={**os.environ, **EGL_ENV})
        page = browser.new_page(viewport={"width": 1600, "height": 900})
        page.on("console", lambda m: console.append(m.text[:300]))
        try:
            page.goto(PML_URL, wait_until="load", timeout=90_000)
            time.sleep(8)
            report["loader_version"] = next((c for c in console if "PolyModLoader initialized" in c), None)
            install_mod(page, f"http://127.0.0.1:{args.mod_port}", out)
            enter_track(page, args.track)
            page.screenshot(path=str(out / "race-start.png"))
            transport.connect(timeout_s=120)
            # The bridge needs a reference line for its observations; give it the lap's own controls
            # (prefix_actions are re-simulated natively; the placeholder points are then unused).
            racing_line = {"schema": "polybot.racing-line.v1", "prefix_actions": actions,
                           "points": [{"tick": i, "position_m": [0, 0, 0], "quaternion_xyzw": [0, 0, 0, 1]}
                                      for i in range(10)]}
            hello = request("hello", {"protocol": "polybot.sim", "protocol_version": 2, "lookahead_count": 12,
                                      "racing_line": racing_line})
            report["hello"] = hello
            reset = request("reset", {"seed": 0, "track_id": "current"})
            episode = reset["episode_id"]
            tick, finished, events = 0, False, []
            trace = [[0, reset["state"]["position_m"]]]
            while tick < len(actions) + 300 and not finished:
                chunk = actions[tick:tick + 250] or [[0, 0, 0]]
                step = request("step", {"episode_id": episode, "ticks": len(chunk), "actions": [
                    {"steer": s, "throttle": t, "brake": b} for s, t, b in chunk]})
                advanced = int(step["ticks_advanced"])
                tick += advanced
                trace.append([tick, step["state"]["position_m"]])
                if "finish" in step.get("events", []):
                    finished = True
                    events = step["events"]
                    report["finish_step"] = {k: step[k] for k in ("tick", "ticks_advanced", "events") if k in step}
            (out / "trace.json").write_text(json.dumps(trace))
            report["bridge_finished"] = finished
            report["bridge_finish_tick"] = tick
            report["bridge_last_events"] = events
            time.sleep(1.5)
            page.screenshot(path=str(out / "finish.png"))
            time.sleep(3)
            page.screenshot(path=str(out / "finish-late.png"))
        finally:
            (out / "console.log").write_text("\n".join(console))
            browser.close()
            transport.close()
            server.shutdown()

    report["match"] = bool(report.get("bridge_finished")) and report.get("bridge_finish_tick") == frames
    (out / "report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps({k: report[k] for k in ("headless_frames", "bridge_finished", "bridge_finish_tick",
                                               "lr_ticks_remapped", "match")}))
    return 0 if report["match"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

"""Local-only Chrome wrapper for a single non-real-time worker.

Read a private request batch from a pipe. Never open the game client, use a server,
send tapes to a URL, upload data or write private content to the output stream.
The OS socket restriction is installed before starting Playwright or any descendant.
"""

from __future__ import annotations

import argparse
import ctypes
import ctypes.util
import errno
import json
import socket
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHROME = (
    Path.home()
    / ".cache/ms-playwright/chromium_headless_shell-1234/chrome-headless-shell-linux64/chrome-headless-shell"
)
CACHE = ROOT / ".cache/polytrack/0.6.3"
PREFIX = "https://offline.invalid/"
VERSION = "151.0.7922.34"
ASSETS = {
    "simulation_worker.bundle.js": ("application/javascript", "simulation_worker.bundle.js"),
    "lib/polytrack_physics.js": ("application/javascript", "polytrack_physics.js"),
    "polytrack_physics.wasm": ("application/wasm", "polytrack_physics.wasm"),
}
CSP = (
    "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; "
    "connect-src 'self'; base-uri 'none'; form-action 'none'"
)


def secure_network():
    lib = ctypes.CDLL(ctypes.util.find_library("seccomp") or "libseccomp.so.2")
    ptr, word, integer = ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int

    class Comparator(ctypes.Structure):
        _fields_ = [("arg", ctypes.c_uint), ("op", integer), ("val", ctypes.c_uint64), ("max", ctypes.c_uint64)]

    def define(api, result, *args):
        api.restype = result
        api.argtypes = args

    define(lib.seccomp_init, ptr, word)
    define(lib.seccomp_rule_add_array, integer, ptr, word, integer, word, ctypes.POINTER(Comparator))
    define(lib.seccomp_syscall_resolve_name, integer, ctypes.c_char_p)
    define(lib.seccomp_load, integer, ptr)
    define(lib.seccomp_release, None, ptr)
    ctx = lib.seccomp_init(0x7FFF0000)
    if not ctx:
        raise RuntimeError("filter unavailable")
    try:
        nr = lib.seccomp_syscall_resolve_name(b"socket")
        if nr < 0:
            raise RuntimeError("socket unknown")
        # Any new non-UNIX socket in this program or its descendants must fail.
        cmp = Comparator(0, 1, socket.AF_UNIX, 0)
        if lib.seccomp_rule_add_array(ctx, 0x00050000 | errno.EPERM, nr, 1, ctypes.byref(cmp)) != 0:
            raise RuntimeError("install")
        if lib.seccomp_load(ctx) != 0:
            raise RuntimeError("load")
    finally:
        lib.seccomp_release(ctx)
    for family in (socket.AF_INET, socket.AF_INET6):
        try:
            with socket.socket(family):
                pass
        except OSError as error:
            if error.errno != errno.EPERM:
                raise
        else:
            raise RuntimeError("internet socket allowed")


def run(track, requests):
    secure_network()
    from playwright.sync_api import sync_playwright

    if track not in json.loads((ROOT / "results/research/acg-audit/replay.json").read_text())["tracks"]:
        raise ValueError("track")
    if not isinstance(requests, list) or not all(
        set(r) == {"target", "recording"}
        and isinstance(r["recording"], str)
        and type(r["target"]) is int
        and r["target"] > 0
        for r in requests
    ):
        raise ValueError("request schema")
    init = (CACHE / "init.json").read_text()
    source = (CACHE / "tracks" / (track + ".json")).read_text()
    script = (ROOT / "tools/acg_browser_message.js").read_text()
    log = []
    errors = []

    def handle(route):
        r = route.request
        path = r.url.removeprefix(PREFIX)
        if (
            r.method != "GET"
            or r.post_data_buffer is not None
            or not r.url.startswith(PREFIX)
            or (path and path not in ASSETS)
        ):
            errors.append("unexpected resource request")
            route.abort()
            return
        log.append(path)
        if not path:
            mime = "text/html"
            body = b"<!doctype html><meta charset=utf-8><title>Offline worker check</title>"
        else:
            mime, item = ASSETS[path]
            body = (CACHE / item).read_bytes()
        route.fulfill(status=200, content_type=mime, body=body, headers={"Content-Security-Policy": CSP})

    def deny_socket(s):
        errors.append("socket request")
        s.close()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=CHROME,
            headless=True,
            args=[
                "--disable-background-networking",
                "--disable-sync",
                "--no-first-run",
                "--disable-component-update",
                "--disable-breakpad",
                "--disable-crash-reporter",
                "--host-resolver-rules=MAP * ~NOTFOUND",
            ],
        )
        if browser.version != VERSION:
            raise RuntimeError("unexpected Chrome version")
        context = browser.new_context(offline=True, service_workers="block", accept_downloads=False)
        context.route("**/*", handle)
        context.route_web_socket("**/*", deny_socket)
        page = context.new_page()
        workers = []
        page.on("worker", lambda w: workers.append(w.url))
        page.on("pageerror", lambda _: errors.append("page error"))
        page.goto(PREFIX, wait_until="load")
        result = page.evaluate(script, dict(init=init, track=source, requests=requests))
        context.close()
        browser.close()
    if errors or workers != [PREFIX + "simulation_worker.bundle.js"] or sorted(log) != sorted(["", *ASSETS]):
        raise RuntimeError("native worker asset inventory error")
    return dict(**result, chrome=VERSION, assets=log, restricted=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("track")
    args = parser.parse_args()
    t = time.monotonic()
    try:
        x = run(args.track, json.load(sys.stdin))
    except Exception as err:
        # A Playwright exception can include fragments of evaluated inputs. Keep the message private.
        print("Local worker failed:", type(err).__name__, file=sys.stderr)
        raise
    x.update(elapsed_ms=round(1000 * (time.monotonic() - t)))
    print(json.dumps(x))

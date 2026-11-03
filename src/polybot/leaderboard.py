"""Decode PolyTrack leaderboard input recordings into per-tick controls.

A recording stores, for each of the five keys (up, right, down, left, reset),
the physics frames at which that key toggles. Each list is a 24-bit
little-endian count followed by 24-bit deltas; the five lists are concatenated,
deflated and encoded as unpadded URL-safe base64. One frame is one 1 ms physics
tick, the same tick the bridge advances, so decoded controls can be replayed
with the bridge's saved-run path (``prefix_actions``).

Leaderboard exports come from ``tools/export_leaderboard.js``.
"""

from __future__ import annotations

import argparse
import base64
import json
import zlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np

KEYS = ("up", "right", "down", "left", "reset")
MAX_FRAMES = 5_999_999
EXPORT_SCHEMA = "polybot.leaderboard-export.v1"

# Official 0.6.3 track ids (content hashes; they change with game updates).
OFFICIAL_TRACK_IDS = {
    "Summer 1": "5803f9e963625804e3de3246d043dc7dde847aa32e991f7f7326b0453f1fa038",
    "Summer 2": "7eac4fee1111152cfba4d3737410264ca0f22c7f5a2211e79f0099589b8b48c0",
    "Summer 3": "148826aa16ffaa23dbc453b32cff05e025ddbce1773fc7733cc13d218926515a",
    "Summer 4": "93c7363dfea7fb09ca1d23b72cad5df43a30841d41c8ff25fb544c85bb03c7ae",
    "Summer 5": "7603aaeffa1989a649dfaa8e1804bed4481b49df233e377687d0669899566e52",
    "Summer 6": "c117823cf6788e3247b9ee63a0c091c07352bbe352c650a7790dc6718148c2fa",
    "Summer 7": "e4bcaca3a583bb0eb62a700a69d14e89c852f0c5bf740fca76e0519ebdfc9ab1",
}


class RecordingError(ValueError):
    """Raised when a serialized recording cannot be decoded."""


@dataclass(frozen=True, slots=True)
class Recording:
    """Toggle frames for each key; a key is pressed after an odd number of toggles."""

    up: tuple[int, ...]
    right: tuple[int, ...]
    down: tuple[int, ...]
    left: tuple[int, ...]
    reset: tuple[int, ...]

    def toggles(self) -> tuple[tuple[int, ...], ...]:
        return (self.up, self.right, self.down, self.left, self.reset)

    @property
    def last_toggle(self) -> int:
        return max((frames[-1] for frames in self.toggles() if frames), default=0)

    def controls(self, frames: int) -> np.ndarray:
        """Return a ``(frames, 5)`` uint8 array of key states in ``KEYS`` order."""
        if frames < 0:
            raise ValueError("frames must be non-negative")
        result = np.zeros((frames, len(KEYS)), dtype=np.uint8)
        for column, toggles in enumerate(self.toggles()):
            pressed = False
            previous = 0
            for frame in (*toggles, frames):
                if pressed:
                    result[previous:min(frame, frames), column] = 1
                pressed = not pressed
                previous = frame
                if frame >= frames:
                    break
        return result


def _decode_base64(text: str) -> bytes:
    text = text.replace("-", "+").replace("_", "/")
    try:
        return base64.b64decode(text + "=" * (-len(text) % 4), validate=True)
    except ValueError as error:
        raise RecordingError("recording is not valid base64") from error


def _read_list(data: bytes, offset: int) -> tuple[tuple[int, ...], int]:
    if len(data) - offset < 3:
        raise RecordingError("recording is truncated")
    count = int.from_bytes(data[offset:offset + 3], "little")
    offset += 3
    if len(data) - offset < 3 * count:
        raise RecordingError("recording is truncated")
    frames: list[int] = []
    total = 0
    for index in range(count):
        total += int.from_bytes(data[offset + 3 * index:offset + 3 * index + 3], "little")
        frames.append(total)
    if any(later <= earlier for earlier, later in zip(frames, frames[1:], strict=False)):
        raise RecordingError("toggle frames must increase")
    if frames and frames[-1] > MAX_FRAMES:
        raise RecordingError("recording exceeds the maximum frame count")
    return tuple(frames), offset + 3 * count


def decode_recording(text: str) -> Recording:
    try:
        data = zlib.decompress(_decode_base64(text))
    except zlib.error as error:
        raise RecordingError("recording is not valid deflate data") from error
    lists = []
    offset = 0
    for _ in KEYS:
        frames, offset = _read_list(data, offset)
        lists.append(frames)
    return Recording(*lists)


def encode_recording(recording: Recording) -> str:
    """Serialize like the game client (used for tests and round trips)."""
    data = bytearray()
    for frames in recording.toggles():
        data += len(frames).to_bytes(3, "little")
        previous = 0
        for frame in frames:
            data += (frame - previous).to_bytes(3, "little")
            previous = frame
    encoded = base64.b64encode(zlib.compress(bytes(data), 9)).decode("ascii")
    return encoded.replace("+", "-").replace("/", "_").rstrip("=")


def prefix_actions(controls: np.ndarray) -> list[list[int]]:
    """Convert key states to the bridge's per-tick ``[steer, throttle, brake]`` rows.

    Right takes priority over left, matching the bridge's ghost reconstruction.
    """
    steer = np.where(controls[:, 1] == 1, 1, np.where(controls[:, 3] == 1, -1, 0))
    return np.stack([steer, controls[:, 0], controls[:, 2]], axis=1).astype(int).tolist()


def summarize(controls: np.ndarray) -> dict[str, object]:
    frames = len(controls)
    left_right = int(np.sum((controls[:, 1] == 1) & (controls[:, 3] == 1)))
    up_down = int(np.sum((controls[:, 0] == 1) & (controls[:, 2] == 1)))
    return {
        "frames": frames,
        "duty": {key: round(float(controls[:, index].mean()), 4) if frames else 0.0
                 for index, key in enumerate(KEYS)},
        "toggles": {key: int(np.count_nonzero(np.diff(controls[:, index]))) for index, key in enumerate(KEYS)},
        "left_and_right_frames": left_right,
        "up_and_down_frames": up_down,
        "reset_frames": int(controls[:, 4].sum()),
    }


def convert_export(path: Path, output: Path) -> list[dict[str, object]]:
    export = json.loads(path.read_text(encoding="utf-8"))
    if export.get("schema") != EXPORT_SCHEMA:
        raise ValueError(f"{path} is not a {EXPORT_SCHEMA} file")
    output.mkdir(parents=True, exist_ok=True)
    rows = []
    for entry in export["entries"]:
        row: dict[str, object] = {
            "position": entry.get("position"), "id": entry.get("id"),
            "nickname": entry.get("nickname"), "time_s": entry["frames"] / 1000,
            "verified_state": entry.get("verifiedState"),
        }
        if not entry.get("recording"):
            row["error"] = "no recording"
            rows.append(row)
            continue
        try:
            recording = decode_recording(entry["recording"])
        except RecordingError as error:
            row["error"] = str(error)
            rows.append(row)
            continue
        frames = int(entry["frames"])
        controls = recording.controls(frames)
        stem = f"{int(entry['position']):03d}-{entry['id']}"
        np.savez_compressed(
            output / f"{stem}.npz", controls=controls, keys=np.asarray(KEYS),
            toggles=np.asarray([len(item) for item in recording.toggles()]),
        )
        (output / f"{stem}.prefix_actions.json").write_text(
            json.dumps({"track_id": export["track_id"], "lap_time_s": frames / 1000,
                        "prefix_actions": prefix_actions(controls)}),
            encoding="utf-8",
        )
        row.update(summarize(controls), last_toggle_frame=recording.last_toggle, file=f"{stem}.npz")
        rows.append(row)
    summary = {key: export.get(key) for key in (
        "track_name", "track_id", "game_version", "exported_at", "only_verified", "leaderboard_total")}
    summary["entries"] = rows
    (output / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    convert = commands.add_parser("convert", help="decode a tools/export_leaderboard.js export")
    convert.add_argument("export", type=Path)
    convert.add_argument("--output", type=Path, help="default: runs/leaderboard/<export stem>")
    args = parser.parse_args(argv)
    output = args.output or Path("runs/leaderboard") / args.export.stem
    rows = convert_export(args.export, output)
    for row in rows:
        detail = row.get("error") or f"steer toggles {row['toggles']['left'] + row['toggles']['right']}"
        print(f"#{row['position']:>3} {row['time_s']:8.3f}s {row['nickname']!s:24} {detail}")
    print(f"Wrote {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

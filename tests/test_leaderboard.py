from __future__ import annotations

import base64
import json
import zlib

import numpy as np
import pytest

from polybot.leaderboard import (
    EXPORT_SCHEMA,
    Recording,
    RecordingError,
    convert_export,
    decode_recording,
    encode_recording,
    prefix_actions,
)


def _game_serialize(lists: list[list[int]]) -> str:
    """Byte layout of the 0.6.3 client's recording serializer, written independently."""
    data = bytearray()
    for frames in lists:
        data += bytes((len(frames) & 255, len(frames) >> 8 & 255, len(frames) >> 16 & 255))
        for index, frame in enumerate(frames):
            delta = frame if index == 0 else frame - frames[index - 1]
            data += bytes((delta & 255, delta >> 8 & 255, delta >> 16 & 255))
    return base64.urlsafe_b64encode(zlib.compress(bytes(data), 9)).decode().rstrip("=")


def test_decodes_client_layout_and_round_trips() -> None:
    lists = [[0, 70_000, 80_000], [120, 300], [], [500, 900], []]
    recording = decode_recording(_game_serialize(lists))
    assert recording.toggles() == tuple(tuple(item) for item in lists)
    assert decode_recording(encode_recording(recording)) == recording


def test_controls_follow_toggle_parity() -> None:
    recording = Recording(up=(0, 3), right=(2,), down=(), left=(1, 2), reset=())
    controls = recording.controls(5)
    assert controls[:, 0].tolist() == [1, 1, 1, 0, 0]
    assert controls[:, 1].tolist() == [0, 0, 1, 1, 1]
    assert controls[:, 3].tolist() == [0, 1, 0, 0, 0]
    assert prefix_actions(controls) == [[0, 1, 0], [-1, 1, 0], [1, 1, 0], [1, 0, 0], [1, 0, 0]]


def test_rejects_corrupt_recordings() -> None:
    with pytest.raises(RecordingError):
        decode_recording("not*base64")
    truncated = base64.urlsafe_b64encode(zlib.compress(b"\x02\x00\x00\x01")).decode().rstrip("=")
    with pytest.raises(RecordingError):
        decode_recording(truncated)


def test_convert_export_writes_controls_and_summary(tmp_path) -> None:
    export = {
        "schema": EXPORT_SCHEMA, "track_name": "Summer 5", "track_id": "abc", "game_version": "0.6.3",
        "entries": [
            {"position": 1, "id": 7, "nickname": "a", "frames": 10, "verifiedState": 1,
             "recording": encode_recording(Recording((0,), (4, 6), (), (), ()))},
            {"position": 2, "id": 8, "nickname": "b", "frames": 12, "recording": None},
        ],
    }
    path = tmp_path / "export.json"
    path.write_text(json.dumps(export), encoding="utf-8")
    rows = convert_export(path, tmp_path / "out")
    assert rows[0]["toggles"]["right"] == 2 and rows[1]["error"] == "no recording"
    controls = np.load(tmp_path / "out" / "001-7.npz")["controls"]
    assert controls.shape == (10, 5) and controls[:, 0].all()
    saved = json.loads((tmp_path / "out" / "001-7.prefix_actions.json").read_text(encoding="utf-8"))
    assert saved["prefix_actions"][4] == [1, 1, 0] and len(saved["prefix_actions"]) == 10

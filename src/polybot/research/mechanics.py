"""Per-tick physics derivations and mechanic event extraction for recorded laps.

Input is the float32 per-tick state written by ``tools/polysim/record_states.mjs``
(one row per 1 ms tick). Conventions, verified on Summer 5 in Phase 1:

- World y is up. Car-local +z is forward, +y up, +x is the car's **left**.
- Wheel order is front-left, front-right, rear-left, rear-right.
- Positive steering angle steers left; the right key gives negative yaw rate.
- The per-wheel "skid" value is Bullet's ``m_skidInfo`` traction factor: 1 means full
  grip, lower means the tyre is sliding. ``slide = 1 - skid`` is used as the
  per-wheel drift signal (airborne wheels report 1).

Signs used here: lateral velocity, slip angle and yaw rate are positive to the
left. Pitch is positive nose-up; roll is positive when the left side is up.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

TICK_S = 0.001
WHEELS = ("fl", "fr", "rl", "rr")
KEYS = ("up", "right", "down", "left", "reset")
GRAVITY = 9.81  # nominal; the game's gravity constant is not yet measured


@dataclass
class Run:
    position: int
    entry_id: int
    frames: int
    columns: dict[str, int]
    data: np.ndarray  # (ticks, columns) float64

    def col(self, name: str) -> np.ndarray:
        return self.data[:, self.columns[name]]


def load_runs(states_dir: Path) -> list[Run]:
    meta = json.loads((states_dir / "columns.json").read_text(encoding="utf-8"))
    columns = {name: index for index, name in enumerate(meta["columns"])}
    runs = []
    for item in meta["runs"]:
        raw = np.fromfile(states_dir / item["file"], dtype=np.float32).reshape(-1, len(columns))
        runs.append(Run(item["position"], item["id"], item["frames"], columns, raw.astype(np.float64)))
    return runs


def rotate(q: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Rotate vectors v (n,3) by unit quaternions q (n,4, xyzw)."""
    u = q[:, :3]
    t = 2.0 * np.cross(u, v)
    return v + q[:, 3:4] * t + np.cross(u, t)


def _smooth(x: np.ndarray, window: int) -> np.ndarray:
    if window <= 1:
        return x
    kernel = np.ones(window) / window
    padded = np.pad(x, (window // 2, window - 1 - window // 2), mode="edge")
    return np.convolve(padded, kernel, mode="valid")


def derive(run: Run) -> dict[str, np.ndarray]:
    """Physical quantities per tick, in SI units unless named otherwise."""
    n = len(run.data)
    t = run.col("frame") * TICK_S
    pos = run.data[:, [run.columns[c] for c in ("px", "py", "pz")]]
    quat = run.data[:, [run.columns[c] for c in ("qx", "qy", "qz", "qw")]]
    quat = quat / np.linalg.norm(quat, axis=1, keepdims=True)
    fwd = rotate(quat, np.tile([0.0, 0.0, 1.0], (n, 1)))
    up = rotate(quat, np.tile([0.0, 1.0, 0.0], (n, 1)))
    left = rotate(quat, np.tile([1.0, 0.0, 0.0], (n, 1)))

    vel = np.gradient(pos, TICK_S, axis=0)
    v_fwd = np.sum(vel * fwd, axis=1)
    v_left = np.sum(vel * left, axis=1)
    v_up = np.sum(vel * up, axis=1)
    speed = np.linalg.norm(vel, axis=1)
    horizontal_speed = np.hypot(vel[:, 0], vel[:, 2])
    # Accelerations from a 10 ms smoothed velocity to suppress per-tick contact jitter.
    vel_s = np.stack([_smooth(vel[:, k], 10) for k in range(3)], axis=1)
    acc = np.gradient(vel_s, TICK_S, axis=0)
    a_long = np.sum(acc * fwd, axis=1)
    a_lat = np.sum(acc * left, axis=1)
    a_vert = np.sum(acc * up, axis=1)

    heading = np.unwrap(np.arctan2(fwd[:, 0], fwd[:, 2]))
    pitch = np.arcsin(np.clip(fwd[:, 1], -1, 1))
    roll = np.arcsin(np.clip(left[:, 1], -1, 1))
    yaw_rate = _smooth(np.gradient(heading, TICK_S), 5)
    pitch_rate = _smooth(np.gradient(np.unwrap(pitch), TICK_S), 5)
    roll_rate = _smooth(np.gradient(np.unwrap(roll), TICK_S), 5)

    contacts = np.stack([run.col(f"contact_{w}") for w in WHEELS], axis=1)
    n_contact = contacts.sum(axis=1)
    skid = np.stack([run.col(f"skid_{w}") for w in WHEELS], axis=1)
    susp = np.stack([run.col(f"susp_len_{w}") for w in WHEELS], axis=1)
    moving = speed > 2.0
    slip = np.where(moving, np.degrees(np.arctan2(v_left, np.maximum(np.abs(v_fwd), 1e-6))), 0.0)
    energy = 0.5 * speed**2 + GRAVITY * pos[:, 1]
    keys = {k: run.col(f"key_{k}").astype(bool) for k in KEYS}
    impulses = np.stack([run.col(f"impulse{k}") for k in range(4)], axis=1)
    return {
        "t": t, "pos": pos, "fwd": fwd, "up": up, "left": left, "vel": vel,
        "speed": speed, "speed_kmh": run.col("speed_kmh"), "horizontal_speed": horizontal_speed,
        "v_fwd": v_fwd, "v_left": v_left, "v_up": v_up,
        "a_long": a_long, "a_lat": a_lat, "a_vert": a_vert,
        "heading": heading, "pitch": pitch, "roll": roll,
        "yaw_rate": yaw_rate, "pitch_rate": pitch_rate, "roll_rate": roll_rate,
        "slip_deg": slip, "contacts": contacts, "n_contact": n_contact,
        "airborne": n_contact == 0, "slide": 1.0 - skid, "slide_mean": (1.0 - skid).mean(axis=1),
        "slide_rear": (1.0 - skid[:, 2:]).mean(axis=1), "slide_front": (1.0 - skid[:, :2]).mean(axis=1),
        "susp": susp, "susp_mean": susp.mean(axis=1), "steering": run.col("steering"),
        "energy": energy, "keys": keys, "impulse_count": run.col("impulse_count"),
        "impulse_max": impulses.max(axis=1), "next_checkpoint": run.col("next_checkpoint"),
    }


def segments(mask: np.ndarray, *, min_len: int = 1, merge_gap: int = 0) -> list[tuple[int, int]]:
    """Half-open [start, end) runs of True, merging gaps up to merge_gap ticks."""
    mask = np.asarray(mask, dtype=bool)
    edges = np.diff(np.concatenate([[0], mask.astype(np.int8), [0]]))
    starts = np.flatnonzero(edges == 1)
    ends = np.flatnonzero(edges == -1)
    merged: list[list[int]] = []
    for start, end in zip(starts, ends, strict=True):
        if merged and start - merged[-1][1] <= merge_gap:
            merged[-1][1] = end
        else:
            merged.append([start, end])
    return [(s, e) for s, e in merged if e - s >= min_len]


def _window_mean(x: np.ndarray, index: int, before: int, after: int) -> float:
    lo, hi = max(0, index - before), min(len(x), index + after)
    return float(np.mean(x[lo:hi])) if hi > lo else float("nan")


def _common(d: dict[str, np.ndarray], s: int, e: int, progress: np.ndarray | None) -> dict[str, float]:
    last = e - 1
    row = {
        "t_start": float(d["t"][s]), "t_end": float(d["t"][last]), "duration_ms": int(e - s),
        "speed_start_kmh": float(d["speed"][s] * 3.6), "speed_end_kmh": float(d["speed"][last] * 3.6),
        "speed_min_kmh": float(d["speed"][s:e].min() * 3.6),
        "x": float(d["pos"][s, 0]), "y": float(d["pos"][s, 1]), "z": float(d["pos"][s, 2]),
    }
    if progress is not None:
        row["s_start"] = float(progress[s])
        row["s_end"] = float(progress[last])
    return row


def _key_ms(d: dict[str, np.ndarray], s: int, e: int) -> dict[str, int]:
    k = d["keys"]
    return {
        "up_ms": int(k["up"][s:e].sum()), "down_ms": int(k["down"][s:e].sum()),
        "left_ms": int(k["left"][s:e].sum()), "right_ms": int(k["right"][s:e].sum()),
        "up_down_ms": int((k["up"][s:e] & k["down"][s:e]).sum()),
        "no_key_ms": int((~(k["up"] | k["down"] | k["left"] | k["right"]))[s:e].sum()),
    }


def key_presses(d: dict[str, np.ndarray], progress: np.ndarray | None = None) -> list[dict]:
    rows = []
    for key in ("up", "right", "down", "left"):
        for s, e in segments(d["keys"][key]):
            row = {"type": f"press_{key}", **_common(d, s, e, progress),
                   "airborne_frac": float(d["airborne"][s:e].mean())}
            rows.append(row)
    return rows


def turns(d: dict[str, np.ndarray], progress: np.ndarray | None = None, merge_gap: int = 150) -> list[dict]:
    """Steering episodes: same-direction presses merged across gaps <= merge_gap ms."""
    rows = []
    for key, sign in (("left", 1), ("right", -1)):
        for s, e in segments(d["keys"][key], merge_gap=merge_gap):
            presses = segments(d["keys"][key][s:e])
            pressed = int(d["keys"][key][s:e].sum())
            heading_change = float(np.degrees(d["heading"][e - 1] - d["heading"][s]))
            rows.append({
                "type": "turn", "direction": key, **_common(d, s, e, progress),
                "taps": len(presses), "pressed_ms": pressed, "continuity": pressed / (e - s),
                "mean_tap_ms": pressed / max(1, len(presses)),
                "max_steer_angle_deg": float(np.degrees(np.max(np.abs(d["steering"][s:e])))),
                "heading_change_deg": heading_change * sign,
                "max_slip_deg": float(np.max(np.abs(d["slip_deg"][s:e]))),
                "mean_lat_acc": float(np.mean(np.abs(d["a_lat"][s:e]))),
                "max_lat_acc": float(np.max(np.abs(d["a_lat"][s:e]))),
                "airborne_frac": float(d["airborne"][s:e].mean()),
                "mean_slide": float(d["slide_mean"][s:e].mean()),
                "max_slide": float(d["slide_mean"][s:e].max()),
                **_key_ms(d, s, e),
            })
    return rows


def drifts(d: dict[str, np.ndarray], progress: np.ndarray | None = None,
           slip_deg: float = 3.0, slide: float = 0.25, min_ms: int = 30) -> list[dict]:
    """Grounded sliding: |slip angle| above slip_deg or mean tyre slide above
    ``slide``, with at least two wheels down."""
    grounded = d["n_contact"] >= 2
    mask = grounded & ((np.abs(d["slip_deg"]) > slip_deg) | (d["slide_mean"] > slide)) & (d["speed"] > 5)
    rows = []
    for s, e in segments(mask, min_len=min_ms, merge_gap=10):
        slip = d["slip_deg"][s:e]
        rows.append({
            "type": "drift", **_common(d, s, e, progress),
            "direction": "left" if np.mean(slip) > 0 else "right",
            "max_slip_deg": float(np.max(np.abs(slip))), "mean_slip_deg": float(np.mean(np.abs(slip))),
            "mean_slide": float(d["slide_mean"][s:e].mean()), "max_slide": float(d["slide_mean"][s:e].max()),
            "mean_slide_rear": float(d["slide_rear"][s:e].mean()),
            "mean_slide_front": float(d["slide_front"][s:e].mean()),
            "heading_change_deg": float(np.degrees(d["heading"][e - 1] - d["heading"][s])),
            "speed_loss_kmh": float((d["speed"][s] - d["speed"][e - 1]) * 3.6),
            "energy_change": float(d["energy"][e - 1] - d["energy"][s]),
            **_key_ms(d, s, e),
        })
    return rows


def air_time(d: dict[str, np.ndarray], progress: np.ndarray | None = None, min_ms: int = 20) -> list[dict]:
    """All wheels off the ground, with take-off and landing attitude and efficiency."""
    rows = []
    n = len(d["t"])
    for s, e in segments(d["airborne"], min_len=min_ms):
        land = min(e, n - 1)
        contacts_at_land = d["contacts"][land]
        before = _window_mean(d["speed"], land, 15, 0)
        after = _window_mean(d["speed"], land + 30, 0, 20)
        rows.append({
            "type": "air", **_common(d, s, e, progress),
            "takeoff_pitch_deg": float(np.degrees(d["pitch"][s])),
            "takeoff_roll_deg": float(np.degrees(d["roll"][s])),
            "takeoff_v_up": float(d["vel"][s, 1]),
            "apex_height_gain_m": float(d["pos"][s:e, 1].max() - d["pos"][s, 1]),
            "drop_m": float(d["pos"][s, 1] - d["pos"][land, 1]),
            "landing_pitch_deg": float(np.degrees(d["pitch"][land])),
            "landing_roll_deg": float(np.degrees(d["roll"][land])),
            "landing_v_down": float(-d["vel"][land - 1, 1]),
            "pitch_change_deg": float(np.degrees(d["pitch"][land] - d["pitch"][s])),
            "roll_change_deg": float(np.degrees(d["roll"][land] - d["roll"][s])),
            "max_abs_pitch_rate": float(np.degrees(np.max(np.abs(d["pitch_rate"][s:e])))),
            "landing_first_wheels": "".join(w for w, c in zip(WHEELS, contacts_at_land, strict=True) if c) or "none",
            "speed_before_land_kmh": before * 3.6, "speed_after_land_kmh": after * 3.6,
            "landing_efficiency": after / before if before > 0 else float("nan"),
            "landing_impulse_max": float(d["impulse_max"][land:land + 30].max()) if land < n else 0.0,
            **_key_ms(d, s, e),
        })
    return rows


def partial_contact(d: dict[str, np.ndarray], progress: np.ndarray | None = None, min_ms: int = 20) -> list[dict]:
    """One to three wheels on the ground (tilted, two-wheeling, edge riding)."""
    mask = (d["n_contact"] > 0) & (d["n_contact"] < 4)
    rows = []
    for s, e in segments(mask, min_len=min_ms):
        pattern = d["contacts"][s:e].mean(axis=0)
        rows.append({"type": "partial_contact", **_common(d, s, e, progress),
                     "wheel_contact_frac": {w: round(float(p), 3) for w, p in zip(WHEELS, pattern, strict=True)},
                     "max_abs_roll_deg": float(np.degrees(np.max(np.abs(d["roll"][s:e])))), **_key_ms(d, s, e)})
    return rows


def longitudinal(d: dict[str, np.ndarray], progress: np.ndarray | None = None) -> list[dict]:
    """Braking, coasting and up+down overlap episodes."""
    k = d["keys"]
    rows = []
    for name, mask in (
        ("brake", k["down"] & ~k["up"]),
        ("coast", ~k["down"] & ~k["up"]),
        ("up_down", k["up"] & k["down"]),
    ):
        for s, e in segments(mask):
            rows.append({"type": name, **_common(d, s, e, progress),
                         "airborne_frac": float(d["airborne"][s:e].mean()),
                         "mean_a_long": float(d["a_long"][s:e].mean()),
                         "speed_change_kmh": float((d["speed"][e - 1] - d["speed"][s]) * 3.6),
                         "pitch_change_deg": float(np.degrees(d["pitch"][e - 1] - d["pitch"][s])),
                         "steer_ms": int((k["left"] | k["right"])[s:e].sum())})
    return rows


def impacts(d: dict[str, np.ndarray], progress: np.ndarray | None = None) -> list[dict]:
    """Collision impulses, classified as landing (airborne just before) or contact."""
    rows = []
    for s, e in segments(d["impulse_count"] > 0, merge_gap=20):
        was_airborne = bool(d["airborne"][max(0, s - 30):s].any())
        rows.append({"type": "impact", **_common(d, s, e, progress),
                     "kind": "landing" if was_airborne else "contact",
                     "max_impulse": float(d["impulse_max"][s:e].max()),
                     "speed_before_kmh": _window_mean(d["speed"], s, 20, 0) * 3.6,
                     "speed_after_kmh": _window_mean(d["speed"], e + 20, 0, 20) * 3.6})
    return rows


def checkpoints(d: dict[str, np.ndarray]) -> list[dict]:
    cp = d["next_checkpoint"]
    rows = []
    for index in np.flatnonzero(np.diff(cp) > 0) + 1:
        rows.append({"type": "checkpoint", "index": int(cp[index]), "t": float(d["t"][index]),
                     "speed_kmh": float(d["speed"][index] * 3.6)})
    return rows


def all_events(d: dict[str, np.ndarray], progress: np.ndarray | None = None) -> list[dict]:
    return [*key_presses(d, progress), *turns(d, progress), *drifts(d, progress), *air_time(d, progress),
            *partial_contact(d, progress), *longitudinal(d, progress), *impacts(d, progress)]

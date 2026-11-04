"""Render a side-by-side ghost video of two Summer 5 laps (world record vs our best transcript).

Inputs: runs/research/summer-5/compare/{wr,best}.f32 (per-tick states recorded with
tools/polysim/record_pair.mjs). Output: an H.264 MP4 at 1920x1080.

Timeline: the identical first part at 2x, the edited stretch in slow motion, the
finish at 1x, then a hold on the result.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import matplotlib
import numpy as np

from polybot.research import lines, mechanics

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

BG, PANEL, INK, MUTED, LINE, ASPHALT = "#0F1513", "#161E1B", "#E2EAE6", "#92A29A", "#2B3833", "#3A4843"
WR, OURS, GAIN = "#86A2F2", "#FF8B4D", "#3FC08A"
KEYS = [("Up", 1), ("Down", 4), ("Left", 8), ("Right", 2)]


def load(path: Path, columns: dict[str, int]) -> dict[str, np.ndarray]:
    a = np.fromfile(path, dtype=np.float32).reshape(-1, len(columns)).astype(np.float64)
    keys = (
        a[:, columns["key_up"]].astype(int)
        | a[:, columns["key_right"]].astype(int) * 2
        | a[:, columns["key_down"]].astype(int) * 4
        | a[:, columns["key_left"]].astype(int) * 8
    )
    contacts = a[:, [columns[f"contact_{w}"] for w in mechanics.WHEELS]].sum(1)
    return {
        "pos": a[:, [columns["px"], columns["py"], columns["pz"]]],
        "v": a[:, columns["speed_kmh"]],
        "keys": keys,
        "air": contacts == 0,
        "frames": len(a),
        "cp": a[:, columns["next_checkpoint"]],
    }


def schedule(lap_ms: int, edit_start: int, edit_end: int, fps: int) -> list[float]:
    """Lap time (ms) shown on each video frame."""
    times: list[float] = []

    def segment(t0: float, t1: float, speed: float) -> None:
        step = 1000 / fps * speed
        t = t0
        while t < t1:
            times.append(t)
            t += step

    slow_from, slow_to = edit_start - 300, edit_end + 700
    segment(0, slow_from, 2.0)
    segment(slow_from, slow_to, 0.2)
    segment(slow_to, lap_ms, 1.0)
    times += [lap_ms] * fps * 4  # hold on the result
    return times


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dir", type=Path, default=Path("runs/research/summer-5/compare"))
    parser.add_argument("--states", type=Path, default=Path("runs/research/summer-5/states/columns.json"))
    parser.add_argument("--out", type=Path, default=Path("runs/research/summer-5/compare/summer5-ghost-duel.mp4"))
    parser.add_argument("--fps", type=int, default=30)
    args = parser.parse_args()
    cols = {c: i for i, c in enumerate(json.loads(args.states.read_text())["columns"])}
    wr, ours = load(args.dir / "wr.f32", cols), load(args.dir / "best.f32", cols)

    ref = lines.build_reference(wr["pos"])
    grid = np.arange(0.0, ref.length, 5.0)
    t_wr = lines.time_at(lines.project(ref, wr["pos"])["s_mono"], np.arange(1, wr["frames"] + 1) / 1000, grid)
    t_ours = lines.time_at(lines.project(ref, ours["pos"])["s_mono"], np.arange(1, ours["frames"] + 1) / 1000, grid)
    delta = np.nan_to_num((t_ours - t_wr) * 1000)
    t_wr = np.nan_to_num(t_wr)
    n = min(wr["frames"], ours["frames"])
    diff = wr["keys"][:n] != ours["keys"][:n]
    edits = mechanics.segments(diff)
    edit_start, edit_end = edits[0][0], edits[-1][1]

    def progress_index(ms: float) -> int:
        return int(np.clip(np.searchsorted(t_wr, ms / 1000) - 1, 0, len(grid) - 1))

    # ---- figure layout (1920x1080) ----
    fig = plt.figure(figsize=(19.2, 10.8), dpi=100, facecolor=BG)
    ax_map = fig.add_axes([0.03, 0.30, 0.45, 0.60])
    ax_close = fig.add_axes([0.52, 0.48, 0.30, 0.42])
    ax_tel = fig.add_axes([0.84, 0.48, 0.14, 0.42])
    ax_delta = fig.add_axes([0.52, 0.30, 0.46, 0.14])
    ax_in = fig.add_axes([0.06, 0.05, 0.92, 0.19])
    for ax in (ax_map, ax_close, ax_tel, ax_delta, ax_in):
        ax.set_facecolor(PANEL)
        for side in ax.spines.values():
            side.set_color(LINE)
        ax.tick_params(colors=MUTED, labelsize=10)
    fig.text(0.03, 0.955, "Summer 5", color=MUTED, fontsize=16, family="monospace")
    fig.text(0.03, 0.915, "Ours 49.772 s", color=OURS, fontsize=26, weight="bold")
    fig.text(0.215, 0.915, "vs", color=MUTED, fontsize=26)
    fig.text(0.25, 0.915, "World record 49.815 s", color=WR, fontsize=26, weight="bold")
    clock = fig.text(0.98, 0.93, "", color=INK, fontsize=26, family="monospace", ha="right")
    mode = fig.text(0.98, 0.895, "", color=MUTED, fontsize=14, family="monospace", ha="right")
    banner = fig.text(0.045, 0.315, "", color=OURS, fontsize=18, weight="bold", ha="left")

    # map: mirror x so the car's left reads as screen-left
    X = lambda p: -p[:, 0]  # noqa: E731
    ax_map.plot(X(wr["pos"]), wr["pos"][:, 2], color=ASPHALT, lw=6, solid_capstyle="round")
    ax_map.plot(
        X(wr["pos"][edit_start : edit_end + 700]),
        wr["pos"][edit_start : edit_end + 700, 2],
        color=OURS,
        lw=10,
        alpha=0.35,
        solid_capstyle="round",
    )
    for k, f in enumerate(np.flatnonzero(np.diff(wr["cp"]) > 0) + 1):
        ax_map.plot(-wr["pos"][f, 0], wr["pos"][f, 2], "s", color=MUTED, ms=4)
        ax_map.text(-wr["pos"][f, 0] + 8, wr["pos"][f, 2], f"CP{k + 1}", color=MUTED, fontsize=10)
    ax_map.set_aspect("equal")
    ax_map.set_xticks([])
    ax_map.set_yticks([])
    ax_map.set_title("Track map", color=INK, loc="left", fontsize=14)
    (map_wr,) = ax_map.plot([], [], "o", ms=16, mfc="none", mec=WR, mew=3)
    (map_ours,) = ax_map.plot([], [], "o", ms=9, color=OURS)

    # close-up
    ax_close.set_aspect("equal")
    ax_close.set_xticks([])
    ax_close.set_yticks([])
    ax_close.set_title("Close-up · 60 m window, 10 m grid", color=INK, loc="left", fontsize=14)
    (close_wr_path,) = ax_close.plot([], [], color=WR, lw=1.5, alpha=0.35)
    (close_ours_path,) = ax_close.plot([], [], color=OURS, lw=1.5, alpha=0.35)
    (close_wr_trail,) = ax_close.plot([], [], color=WR, lw=4)
    (close_ours_trail,) = ax_close.plot([], [], color=OURS, lw=3)
    (close_wr,) = ax_close.plot([], [], "o", ms=22, mfc="none", mec=WR, mew=3)
    (close_ours,) = ax_close.plot([], [], "o", ms=12, color=OURS)
    grid_lines = [ax_close.axvline(0, color=LINE, lw=1) for _ in range(8)] + [
        ax_close.axhline(0, color=LINE, lw=1) for _ in range(8)
    ]

    # telemetry panel
    ax_tel.set_xticks([])
    ax_tel.set_yticks([])
    ax_tel.set_xlim(0, 1)
    ax_tel.set_ylim(0, 1)
    ax_tel.text(0.08, 0.92, "World record", color=WR, fontsize=13, weight="bold")
    ax_tel.text(0.08, 0.60, "Ours", color=OURS, fontsize=13, weight="bold")
    tel_wr = ax_tel.text(0.08, 0.84, "", color=INK, fontsize=13, family="monospace", va="top")
    tel_ours = ax_tel.text(0.08, 0.52, "", color=INK, fontsize=13, family="monospace", va="top")
    ax_tel.text(0.08, 0.24, "Gap", color=MUTED, fontsize=12)
    tel_gap = ax_tel.text(0.08, 0.06, "", color=INK, fontsize=30, weight="bold", family="monospace")

    # delta chart
    ax_delta.plot(grid, delta, color=OURS, lw=2)
    ax_delta.fill_between(grid, delta, 0, color=OURS, alpha=0.18)
    ax_delta.axhline(0, color=INK, lw=0.8)
    ax_delta.set_xlim(0, ref.length)
    ax_delta.set_ylim(-50, 5)
    ax_delta.set_ylabel("gap (ms)", color=MUTED)
    ax_delta.set_title("Time gap along the lap (our time − WR at the same point)", color=INK, loc="left", fontsize=12)
    delta_cursor = ax_delta.axvline(0, color=INK, lw=1, ls="--")
    (delta_dot,) = ax_delta.plot([], [], "o", color=OURS, ms=6)

    # input timeline (±2 s around the playhead)
    ax_in.set_ylim(0, 4)
    ax_in.set_yticks([3.5, 2.5, 1.5, 0.5], [k for k, _ in KEYS])
    ax_in.set_title("Inputs (upper lane WR, lower lane ours; shaded = edits)", color=INK, loc="left", fontsize=12)
    ax_in.set_xlabel("lap time (s)", color=MUTED)
    in_artists: list = []

    times = schedule(wr["frames"], edit_start, edit_end, args.fps)
    width, height = fig.canvas.get_width_height()
    ffmpeg = subprocess.Popen(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgba",
            "-s",
            f"{width}x{height}",
            "-r",
            str(args.fps),
            "-i",
            "-",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "18",
            "-preset",
            "medium",
            "-movflags",
            "+faststart",
            str(args.out),
        ],
        stdin=subprocess.PIPE,
    )
    edits_seen = 0
    for frame_index, t in enumerate(times):
        i_wr = int(min(t, wr["frames"] - 1))
        i_o = int(min(t, ours["frames"] - 1))
        pw, po = wr["pos"][i_wr], ours["pos"][i_o]
        map_wr.set_data([-pw[0]], [pw[2]])
        map_ours.set_data([-po[0]], [po[2]])
        # close-up around the WR car
        cx, cz, half = -pw[0], pw[2], 30
        ax_close.set_xlim(cx - half, cx + half)
        ax_close.set_ylim(cz - half * 0.75, cz + half * 0.75)
        gx = np.arange(np.floor((cx - half) / 10) * 10, cx + half, 10)[:8]
        gz = np.arange(np.floor((cz - half) / 10) * 10, cz + half, 10)[:8]
        for k, line in enumerate(grid_lines[:8]):
            line.set_xdata([gx[k]] * 2 if k < len(gx) else [np.nan] * 2)
        for k, line in enumerate(grid_lines[8:]):
            line.set_ydata([gz[k]] * 2 if k < len(gz) else [np.nan] * 2)
        a, b = max(0, i_wr - 3000), i_wr + 3000
        close_wr_path.set_data(-wr["pos"][a:b, 0], wr["pos"][a:b, 2])
        close_ours_path.set_data(-ours["pos"][a:b, 0], ours["pos"][a:b, 2])
        close_wr_trail.set_data(
            -wr["pos"][max(0, i_wr - 1500) : i_wr + 1, 0], wr["pos"][max(0, i_wr - 1500) : i_wr + 1, 2]
        )
        close_ours_trail.set_data(
            -ours["pos"][max(0, i_o - 1500) : i_o + 1, 0], ours["pos"][max(0, i_o - 1500) : i_o + 1, 2]
        )
        close_wr.set_data([-pw[0]], [pw[2]])
        close_ours.set_data([-po[0]], [po[2]])

        def keys_text(bits: int) -> str:
            held = [name for name, bit in KEYS if bits & bit]
            return "keys: " + (" + ".join(held) if held else "none")

        def state(run: dict, i: int) -> str:
            return (
                f"{run['v'][i]:6.1f} km/h\n{'airborne' if run['air'][i] else 'grounded'}\n{keys_text(run['keys'][i])}"
            )

        tel_wr.set_text(state(wr, i_wr))
        tel_ours.set_text(state(ours, i_o))
        gi = progress_index(t)
        gap = delta[gi]
        tel_gap.set_text(f"{gap:+.1f} ms")
        tel_gap.set_color(GAIN if gap < -0.05 else INK)
        delta_cursor.set_xdata([grid[gi]] * 2)
        delta_dot.set_data([grid[gi]], [gap])

        for artist in in_artists:
            artist.remove()
        in_artists = []
        t0 = max(0.0, min(t - 2000, wr["frames"] - 4000))
        t1 = t0 + 4000
        ax_in.set_xlim(t0 / 1000, t1 / 1000)
        for s, e in edits:
            if e > t0 and s < t1:
                in_artists.append(
                    ax_in.add_patch(
                        Rectangle((s / 1000, 0), max((e - s) / 1000, 0.004), 4, color=OURS, alpha=0.18, lw=0)
                    )
                )
        lo, hi = int(t0), int(min(t1, n))
        for row, (_, bit) in enumerate(KEYS):
            y = 3 - row
            for run, color, lane in ((wr, WR, 0.52), (ours, OURS, 0.08)):
                pressed = (run["keys"][lo:hi] & bit) != 0
                for s, e in mechanics.segments(pressed):
                    in_artists.append(
                        ax_in.add_patch(Rectangle(((lo + s) / 1000, y + lane), (e - s) / 1000, 0.38, color=color, lw=0))
                    )
        in_artists.append(ax_in.axvline(t / 1000, color=INK, lw=1, ls="--"))

        edits_seen = sum(1 for s, _ in edits if s <= t)
        clock.set_text(f"{min(t, wr['frames']) / 1000:6.3f} s")
        if t >= wr["frames"]:
            mode.set_text("finish")
            banner.set_text("Finish: 43 ms faster with 10 input edits")
        elif edit_start - 300 <= t < edit_end + 700:
            mode.set_text("slow motion 0.2×")
            banner.set_text(f"Edit {edits_seen} of {len(edits)}" if edits_seen else "Edits begin at 39.667 s")
        else:
            mode.set_text("2× speed" if t < edit_start else "1× speed")
            banner.set_text("Identical inputs until 39.667 s" if t < edit_start else "")
        if t >= ours["frames"] and t < wr["frames"]:
            banner.set_text("Our car has finished: 49.772 s")

        fig.canvas.draw()
        ffmpeg.stdin.write(fig.canvas.buffer_rgba())
        if frame_index % 300 == 0:
            print(f"frame {frame_index}/{len(times)}", flush=True)
    ffmpeg.stdin.close()
    ffmpeg.wait()
    print(f"wrote {args.out} ({len(times)} frames, {len(times) / args.fps:.1f} s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

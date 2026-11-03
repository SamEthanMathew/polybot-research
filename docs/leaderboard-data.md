# Leaderboard runs as training data

PolyTrack leaderboard recordings store the exact frame at which each key
(up, right, down, left, reset) toggles. One frame is one 1 ms physics tick, so
a decoded recording is a complete, deterministic input transcript of a player's
lap. `polybot.leaderboard` converts it into the bridge's per-tick
`[steer, throttle, brake]` rows (`prefix_actions`).

The leaderboard API (`https://vps.kodub.com/v6/`) answers only requests made
from the game's own page, so the exporter runs inside that page. It performs
the same read-only requests the game makes when showing a leaderboard and
loading a ghost, paced at 0.75 s.

## Option A: headless, from a terminal

```text
pip install playwright
playwright install chromium
python tools/fetch_leaderboard.py            # writes runs/leaderboard/summer-5-top50.json
```

Pass `--chromium /path/to/chrome` to use an existing browser binary.

## Option B: any desktop browser

1. Open <https://app-polytrack.kodub.com/0.6.3/> and wait for the menu.
2. Open developer tools (F12, or Cmd+Option+J on macOS) and select **Console**.
3. Paste the contents of `tools/export_leaderboard.js` and press Enter. Chrome
   may ask you to type `allow pasting` first.
4. The browser downloads `summer-5-top50.json`. Copy it to `runs/leaderboard/`.

Edit `TRACK_NAME`, `TRACK_ID` and `TOP_N` at the top of the script for other
tracks; official 0.6.3 track ids are in `polybot.leaderboard.OFFICIAL_TRACK_IDS`.

## Decode

```text
python -m polybot.leaderboard convert runs/leaderboard/summer-5-top50.json
```

This writes to `runs/leaderboard/summer-5-top50/`:

- `NNN-<id>.npz`: `controls`, a `(lap_ms, 5)` uint8 array of key states.
- `NNN-<id>.prefix_actions.json`: bridge-ready per-tick rows.
- `summary.json`: time, key duty cycles, toggle counts and overlapping-key
  frames for each run.

`runs/` is gitignored; exports contain player nicknames and should not be
committed.

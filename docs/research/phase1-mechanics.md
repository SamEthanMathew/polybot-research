# Phase 1: Summer 5 mechanics, splits and line choice (2026-11-03)

All 50 top Summer 5 laps were replayed headless and every 1 ms tick was
recorded: 2.49M ticks × 69 physics fields. Every mechanic event was then
extracted and laps were compared on a common track coordinate. Raw outputs are
under gitignored `runs/research/summer-5/` (§7 lists the files). This document
holds the findings; the research log holds the run record.

**Status of claims:** results labelled *causal* come from savestate
experiments in the simulator. Results labelled *association* are correlations
across the 50 human runs and need counterfactual confirmation (phase 2+).

## 1. Conventions established

Verified from the data (`src/polybot/research/mechanics.py` docstring):

- World y is up. Car-local +z is forward and **+x is the car's left**.
- Wheel order is front-left, front-right, rear-left, rear-right.
- Positive steering angle steers left (WR lap range: 7° left to 16° right).
- The per-wheel "skid" value is Bullet's `m_skidInfo` **traction factor** (1 = full grip).
  `slide = 1 − skid` correlates with slip angle (r = 0.55–0.67) and is the tyre-sliding signal.
- The track has 8 checkpoints plus the finish, so 9 sections.
- The leaderboard frame count equals the physics tick count.

## 2. What a top lap is made of

Medians across the top 50 (Summer 5, lap ≈ 50 s, 3,954 m along the WR path):

| Mechanic | Per lap |
| --- | --- |
| Airborne | 5 jumps, **7.3 s in the air** (≈ 15% of the lap) |
| Up+down held together | 1.9 s; **97.4% of it while airborne** |
| Brake (down without up) | 9.5 episodes; 55% of brake time is airborne |
| Steering | 127 presses, 34 turn episodes; 2 taps per turn; 58 ms mean tap; continuity (pressed / episode span) 0.91 |
| Tyre sliding (mean slide > 0.25) | about 8 s; large slip angles are rare (median per-episode max 0.9°, p90 2.9°, max 27°) |
| Partial contact (1–3 wheels) | 12 episodes, about 2 s |
| Wall/object contacts | 0–4 per lap (36 contact impacts in total over 50 laps) |
| Speed | mean 284 km/h, max 496–514 km/h |

"Drift" in this game is mostly tyre sliding at small slip angles, not
large-angle drifting. Run-level associations with lap time (Spearman, n = 50):

- More up+down time → faster (ρ = −0.32).
- More drift time (0.40), more turn episodes (0.44) and more partial contact (0.34) → slower.
- Mean speed −0.90 (expected).

## 3. Air control (H1): causal

`tools/polysim/air_control.mjs` restores the WR's take-off savestate at each
of its 5 jumps and holds fixed keys through the flight.

- **Only the down key acts in the air.** Up, left, right and left+right give
  exactly the same flight attitude as no keys. Down, with or without up, adds
  nose-up rotation. Example (jump 1): landing pitch −25.0° with no keys vs
  −15.2° holding down.
- So "up+down in the air" is **down for pitch control, with up held** so
  throttle is already applied at touchdown. Up in the air does change hidden
  state (memory hashes differ; likely a throttle/engine state) without changing
  attitude.
- **Down-duration sweep** (up held; outcome = progress along the WR's direction
  500 ms after its landing). The WR's down timing is close to the best tested at
  every jump: possible gains are 0.00, 0.31, 0.02, 0.03 and 0.10 m (≤ about 7 ms in
  total). Landing pitch moves smoothly with down duration (e.g. −25° → −15° over
  0–1 s at jump 1).
- **Jump 2** (s ≈ 1,300 m, 24° take-off kicker, 2.4 s flight) responds
  *chaotically*: outcomes swing by ±2 m between nearby down durations. It is a
  candidate for search.
- Changing air inputs and then replaying the recorded inputs afterwards almost
  always fails to finish. Small landing differences compound, so open-loop
  replay is not a valid outcome measure. Phase 2 search must re-optimise the inputs
  after each change.

## 4. Splits and where time is won

Checkpoint splits (s): WR vs best of 50 (rank holding the best).

| Section | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| WR | 7.623 | 5.612 | 4.147 | 5.843 | 3.216 | 7.804 | 10.195 | 3.793 | 1.582 |
| Best | 7.622 (#2) | 5.576 (#4) | 4.129 (#7) | 5.752 (#13) | 3.213 (#4) | 7.804 (#1) | 10.077 (#2) | 3.791 (#3) | 1.582 (#1) |
| ρ(split, lap) | 0.27 | 0.55 | 0.17 | 0.38 | 0.36 | 0.27 | 0.58 | 0.75 | 0.74 |

- **Sum of best checkpoint splits: 49.546 s, 0.269 s below the WR.** The WR holds the
  best split in only 2 of 9 sections. Its biggest deficits are section 7 (0.118 s)
  and section 4 (0.091 s). This is a loose target: states at section boundaries
  differ, so splits cannot simply be combined. Splicing in phase 2 will test it.
- The 5 m-bin sum of best (47.84 s) is not meaningful as a target (noise
  adds up over 790 bins) and is reported only for completeness.
- **Time-loss map** (`figures/phase1-lines-timeloss.png`, middle panel). Runs
  differ most at s ≈ 1,050–1,200 m (a heavy-sliding section, median slide up to
  0.9), around jump 2's landing (≈ 1,400 m) and at 2,430–2,620 m (start of
  section 7). Elsewhere top laps are within about 1 ms per 5 m of each other.
- Sections 8–9 (the final 680 m) correlate most with final rank (ρ ≈ 0.75).

## 5. Driver line choice

Lateral offset `d` (m, + = left of the WR path) per 5 m bin, compared with time
over the next 100 m, controlling for entry speed **and** each run's pace
elsewhere in the lap (partial Spearman), with Benjamini-Hochberg FDR.

- **Calibration:** with run labels permuted, 0 significant bins in 9 of 10
  permutations (9 in one). The real data has 424 significant bins
  (q < 0.1), forming **37 regions** (bins overlap through the 100 m window, so
  regions are the unit). These are associations, but not statistical artefacts.
- Strongest regions (partial ρ; negative = being further left is faster):

| s (m) | ρ | Faster side | Spread of lines (IQR, m) | WR vs median line |
| --- | --- | --- | --- | --- |
| 495–775 | −0.89 | left | 1.3 | +0.8 m (left) |
| 2,435–2,615 | −0.84 | left | 4.1 | +4.0 m (left) |
| 815–955 | −0.75 | left | 1.0 | +0.6 m |
| 140–275 (jump 1) | +0.74 | right | 1.8 | −0.3 m |
| 295–370 | −0.72 | left | 1.2 | −1.0 m (right; WR on the slower side) |
| 1,580–1,680 | −0.65 | left | 2.1 | −1.6 m (right; WR on the slower side) |

  In 6 of the 8 strongest regions the WR is on the faster side; in 2 it is not.
  Those two are candidate improvements for the WR's line.
- **Sustained deviations** (|d − median| > 1.5 m for ≥ 20 m; gain over the
  deviation plus the next 100 m vs the median run). 275 deviations; 115 net
  faster. The largest gains are all in the same place: runs #2, #3, #4, #5, #16,
  #18–#20 and #27 took a line **3.6–8.5 m further left at s ≈ 2,460–2,700 m** and
  gained 0.06–0.15 s there. This is the clearest example of a path change that
  paid off, in the section where the WR loses most to the best split.
- **Distinct line families** (k-means on the lateral profile per section):
  - Section 7: a wider-left family (19 runs, includes the WR) is 0.049 s faster
    than the other (Kruskal p = 0.019).
  - Section 2: the WR's family is 0.018 s faster (p = 0.010).
  - Other sections show families with no significant time difference.
- **Alternative route.** Run #4 (4th, 49.933 s) takes a different route at the
  start: up to 72 m to the right of everyone else for 5.1 s (the wide opening
  descent before checkpoint 1). It reaches checkpoint 1 0.14 s slower than the
  best and recovers later. One sample, so it is weak evidence that the alternative is
  slower, but it shows the track admits route choices that QD search should keep.
  The progress mapping is distorted there (visible as the #4 spike in the bottom
  panel of the figure).

## 6. Recurring events (same jump/turn/drift across all runs)

Associations with time over the following 200 m (Spearman, n = 50):

- **Jumps 3–5** (s ≈ 1,766, 1,846, 2,189 m): landing efficiency (speed 50 ms after
  / before touchdown) ρ = −0.93 to −0.98; shorter flight ρ = +0.72 to +0.83.
  Entry speed is confounded with both, so these need the counterfactual
  treatment from §3.
- **Jump 1:** more nose-down take-off pitch → faster (ρ = −0.71).
- **Drift at s ≈ 2,417 m** (start of section 7): longer drift → faster downstream
  (ρ = −0.73). The only slide where more sliding helps.
- **Drift at s ≈ 833 m:** longer or stronger sliding → slower (ρ = 0.58–0.61).
- **Turns at 3,357 and 3,652 m:** higher minimum or exit speed → faster (ρ ≈ −0.7 to −0.8);
  these also relate to final rank (ρ ≈ −0.6), consistent with sections 8–9 deciding rankings.

## 7. Data products (`runs/research/summer-5/`)

| File | Content |
| --- | --- |
| `states/*.f32`, `columns.json` | Raw per-tick physics (69 fields) for all 50 laps |
| `phase1/per_tick/NNN.npz` | Derived per tick: s, d, h, speeds (fwd/lateral/vertical), accelerations, heading, pitch, roll and rates, slip angle, slide (front/rear/mean), wheel contacts, suspension, steering angle, energy, keys |
| `phase1/events.csv` | 13,671 events with start/end time, duration, s range, speeds and type-specific fields: key presses; turns (direction, taps, continuity, tap length, steer angle, heading change, slip, lateral acceleration, keys); drifts (slip, slide front/rear, speed loss, energy change); air (take-off/landing pitch and roll, vertical speeds, apex, drop, first wheels down, landing efficiency, keys held); partial contact; brake / coast / up+down episodes; impacts (landing vs contact); off-route |
| `phase1/checkpoints.csv` | Split times per run |
| `phase1/bins.csv` | Per 5 m: time stats, line spread, mechanics fractions, line-choice statistics |
| `phase1/line_regions.csv`, `deviations.csv`, `section_lines.csv`, `event_slots.csv` | Line-choice regions, sustained deviations, line families, recurring-event associations |
| `phase1/air_control.json`, `air_control_sweep.json` | H1 savestate experiments |

Regenerate: `node tools/polysim/record_states.mjs --export runs/leaderboard/summer-5-top50.json`,
`python tools/phase1_analysis.py`, `node tools/polysim/air_control.mjs --export runs/leaderboard/summer-5-top50.json`.

## 8. Implications for phase 2

1. Seed bruteforce with the WR and focus first on section 7 (2,430–2,720 m),
   where the WR loses 0.118 s to the best split and other drivers' left line gained
   up to 0.15 s, and on section 4 (0.091 s).
2. Air inputs: down timing is near-optimal on the WR except possibly jump 2
   (chaotic). Down is the only air control, so air-phase operators only need
   down-key timing; steering and up in the air are irrelevant to attitude.
3. Open-loop replay after a change fails, so operators must re-optimise
   downstream inputs (TAS-style windows) rather than splice raw human inputs.
4. Keep route alternatives (run #4's start) and wider-line families as distinct
   archive cells instead of collapsing to the WR line.

## 9. Limitations

- The reference line is the WR path. Off-route stretches (run #4) distort progress locally.
- Observational associations (§§2, 4–6) are across only 50 elite, similar laps.
- Thresholds (slide > 0.25, 20 ms air minimum, 150 ms turn merge gap) are
  judgement calls, documented in code.
- Gravity is assumed to be 9.81 m/s² for the energy measure.
- The air-control outcome is short-horizon (500 ms after landing); full-lap effects need search.

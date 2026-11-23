# S2 evaluation report: safe-set terminal value (g1-pulse-ss) vs G1 (g1-pulse)

Written 2026-11-23 by the detached evaluator (`runs/research/s1/evaluator/`). Declaration: log "S2 declaration"
(2026-11-22, commit 3f2bba8). Base laps and known gaps come from PolyTAS (github.com/nickita-khylkouski/polytrack-tas,
MIT). Every lap is a full headless replay from t = 0 plus the game's own Verify (game 0.6.3); none is in-browser
verified, and PolyTAS is faster on every track. Data: `runs/research/s2/{bench,eval}/` (gitignored).

## 1. Integrity and audit: PASS

- `integrity.json` (script `integrity.py`): 25/25 runs as declared, clean at 3f2bba8, frozen safe set (r 2 m, 30°), and
  game-file hashes equal to the control's.
- `audit.json`: 25/25 final laps re-replayed in a fresh process per track at the reported frame, with Verify true.
- Control: the 25 S1 g1-pulse runs (628f635, clean; audited in S1). `tests/test_search_g1.mjs` passes 5/5 today.

## 2. Declared score (`score.json`, `tools/score_s2.py` unchanged): PASS

18/25 pairs faster (bar 15; 5 losses, 2 ties), median +11 ms (CI [3, 37]), exact Wilcoxon on 23 non-zero pairs
p = 0.030 (bar 0.05).

| track | control − ss, seeds 2–6 (ms) | faster | median [CI] | p |
| --- | --- | --- | --- | --- |
| summer-5 | −29, −11, −10, 11, 0 | 1/5 | −10 [−29, 11] | 0.625 |
| winter-3 | 45, 50, 81, 39, 37 | 5/5 | 45 [37, 81] | 0.0625 |
| winter-5 | 11, 15, 6, 10, 0 | 4/5 | 10 [0, 15] | 0.125 |
| desert-1 | 47, 3, 8, −60, −61 | 3/5 | 3 [−61, 47] | 0.8125 |
| summer-7 | 37, 38, 21, 24, 35 | 5/5 | 35 [21, 38] | 0.0625 |

Best ss laps (context only): summer-5 49.704 s, winter-3 34.281 s, winter-5 18.288 s, desert-1 25.048 s,
summer-7 31.091 s. The S1 control's best remains faster on summer-5 (49.689 s) and desert-1 (25.047 s).

## 3. Reported and exploratory analyses (gate nothing; `4a`–`4f`, script `exploratory.py`)

| track | gap recovered ss, median [range] | gap recovered G1 | finished passes ss / G1 | lookup misses | gain total / before horizon, ss | same, G1 |
| --- | --- | --- | --- | --- | --- | --- |
| summer-5 | 0.242 [0.129, 0.317] | 0.220 | 361/665, 535/641 | 42% | 209 / 397 | 248 / 310 |
| winter-3 | 0.516 [0.365, 0.610] | 0.239 | 471/662, 475/663 | 46% | 398 / 394 | 146 / 225 |
| winter-5 | 0.070 [0, 0.114] | 0.006 | 74/640, 501/640 | 64% | 51 / 61 | 9 / 0 |
| desert-1 | 0.523 [0, 0.700] | 0.485 | 173/656, 559/640 | 61% | 261 / 306 | 324 / 292 |
| summer-7 | 0.350 [0.210, 0.380] | 0 | 281/779, 496/687 | 48% | 155 / 123 | 0 / 0 |
| pooled | 0.280 | 0.183 | | | 1074 / 1281 | 727 / 827 |

Gains are in ms summed over five seeds. Pooled gap recovered is the median over 25 laps. Median gain at
25 / 50 / 75 / 100% of budget (ms), ss vs G1:

| track | ss | G1 |
| --- | --- | --- |
| summer-5 | 0 / 29 / 29 / 45 | 7 / 25 / 33 / 41 |
| winter-3 | 24 / 55 / 68 / 82 | 0 / 15 / 21 / 38 |
| winter-5 | 0 / 0 / 0 / 11 | 0 / 0 / 0 / 1 |
| desert-1 | 0 / 16 / 49 / 68 | 11 / 32 / 60 / 63 |
| summer-7 | 21 / 24 / 25 / 35 | 0 / 0 / 0 / 0 |

Compute: equal budgets (overshoot under 0.8% in both arms); 34.9 h vs 31.6 h wall on a shared machine.

## 4. Reading and decision

- The declared rule passes. The effect is clear on winter-3 and summer-7 and small on winter-5. Summer-5 shows no
  improvement, and desert-1 is mixed with two losses of about 60 ms (seed 5 never leaves the base lap).
- The stated risk appeared: fewer finished passes on four of five tracks (winter-5: 12% vs 78%).
- Not shown: which part of the score matters, or why tracks differ. No ablation of the value was declared.
- Erratum: the declaration's risk note says dev safeset finished 7–13 passes; round 2 on the Summer 5 record finished 2
  of 41. It affects no arm, rule or scorer.
- Per the instructions the evaluator stops after S2. S3 needs the user's approval.

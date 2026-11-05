# Method plan: from a search backbone to a publishable method (2026-11-04)

Status: plan. The backbone (M1) is under test (log 2026-11-04). The novel components below are built and
evaluated only on top of a backbone that has beaten compute-matched bruteforce. The paper's method claim is
"each component reduces the compute needed to reach a given lap time, or reaches a better time at equal
compute", shown by ablation over 5 seeds.

## 1. Backbone: forward receding-horizon search (M1)

Full-lap passes in 1 s segments with sampled candidate edits, a 3 s lookahead that follows the current
best lap, a time-optimising score with line/speed/heading penalties, and a commit. It re-optimises everything
downstream, so it has no chaos horizon. Its cost is dominated by candidates × lookahead.

## 2. Novel component A: demonstration-initialised proposal policy with search distillation

Random edits are wasteful: almost all candidates are worse than the continuation. Replace them with a learned
proposal distribution π(edit | state, reference context):

- *Status 2026-11-05: the SFT stage as specified here failed its declared offline bar and is not built online (log, "SFT prior result"). Distillation is under test in P4b.*
- **SFT stage (imitation):** pretrain π on human laps. Targets are the *differences* between human runs at
  aligned track positions (how a different elite driver would have pressed keys from a similar state), drawn
  from the 2.49M recorded human ticks. This gives a prior over plausible, human-like corrections.
- **Search distillation (expert iteration):** M1 logs, per segment, the candidates it tried and which one won.
  π is retrained on winners (advantage-weighted by the score gap), with human data kept in every batch.
- **Use:** M1 samples a share of its candidates from π (mixture with random edits for exploration).
- **Measured by:** candidates per segment needed to match M1-random's gain per tick, and final lap at equal
  compute. Ablations: random only; SFT only; distillation only; both.

This is the SFT → search → distill loop from the ARGO proposal, now attached to a search that works,
with a precise role and a cost metric.

## 3. Novel component B: line/route archive (stepping stones)

M1 improves around one reference line. Phase 1 shows alternative human lines exist (37 line-choice regions;
section 7's left line was worth −26 ms even with a costly transfer; run #4's alternative route). Keep an archive of
references per section, each a line family from the human laps, and let M1 passes *switch reference* at section boundaries
(V2's reference switching, without the repair toll because M1 re-optimises forward). Cells: (section, line family).
Selection: by the best verified time through the section and its exit state.

- **Measured by:** best lap at equal compute vs single-reference M1; the stepping-stone attribution (share of the
  final lap's sections that came from a non-WR line family).

## 4. Optional component C: learned time-to-go at the horizon

A critic predicting time-to-go from the state at the end of the lookahead could shorten the lookahead from 3 s to
~1 s (2× fewer ticks per candidate). Trained on every completed pass (exact time-to-go labels).
Only if A and B leave compute as the binding constraint.

## Experimental protocol (confirmatory, to be declared before running)

- Summer 5 primary, Summer 1 replication; 5 seeds; B fixed per arm; all times verified (full replay + game Verify),
  headline times also in-browser.
- Arms: A0 bruteforce, M1 (random proposals), M1+A, M1+B, M1+A+B.
- Primary metric: best verified lap at B; secondary: ticks to reach fixed targets (WR − 25 ms, WR − 50 ms, ...).

## Data to start collecting now (no effect on search behaviour)

- Per segment in M1: state features at the segment start, every candidate's edit descriptor and score, the winner.
  These are the distillation training data for component A. Add the logging as a declared, behaviour-neutral change
  after the current M1 test.

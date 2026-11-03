# Paper outline (working draft)

Working title: *Stepping Stones and Human Priors: Search Efficiency for
Time-Optimal Control with Exact Demonstrations*

## Abstract (to be written last)

## 1. Introduction
- Time-trial racing as a clean testbed: deterministic physics, exact verifiable
  objective, exact human demonstrations at millisecond resolution.
- Question: do diversity-preserving archives and demonstration-trained proposals
  make search more efficient than TAS-style bruteforce, and do slower stepping
  stones matter?
- Contributions (only those supported by evidence by submission time).

## 2. Related work
Go-Explore and descendants; quality-diversity (MAP-Elites, CVT, CMA-ME);
Expert Iteration / AlphaZero; TAS bruteforce (TMInterface); racing RL
(Linesight, GT Sophy, BeTAIL, DeltaZero); learning from demonstrations
(RLPD, IBRL, PostBC). Sources in `docs/research/literature-review.md`.

## 3. Setting
- Headless simulator, savestates, fidelity oracle (all human runs reproduced).
- Data: top-k human recordings; decoding; per-tick state.
- Compute metric and verification protocol.

## 4. Methods
- Baseline: bruteforce from the WR, with and without human-run splicing.
- Time-indexed QD archive (TRACE core).
- Proposers: BC on human laps; ExIt-updated on archive elites.

## 5. Experiments
- Search efficiency curves (improvement vs simulator ticks), ≥ 5 seeds, CIs.
- Stepping-stone attribution.
- Ablations: descriptors, selection terms, operators, proposer.
- Generalisation: Summer 1.

## 6. Mechanics findings
H1 (up+down in the air), landing attitude, other measured mechanics and anomalies.

## 7. Limitations, ethics
Proprietary game; no submissions; data handling; permission from developer.

## Claims-evidence table

Update whenever a result changes support for a claim.

| Claim | Evidence so far | Status |
| --- | --- | --- |
| The headless simulator reproduces human runs exactly | 50/50 Summer 5 top-50 laps exact to the ms (direct and via the game's Verify); byte-identical across 4 instances; savestates byte-exact (log 2026-11-03) | supported on one track; extend to Summer 1 |
| Archive search beats bruteforce per simulator tick | none | open |
| Demonstration-trained proposer improves archive search | none | open |
| Slower stepping stones contribute to the best laps | none | open |
| Up+down in the air is a useful mechanic (H1) | correlation −0.33 between up+down time and lap time in top 50; consistent use at about 4 s by the top six | weak, observational |
| Best found lap beats the human WR | none | open |

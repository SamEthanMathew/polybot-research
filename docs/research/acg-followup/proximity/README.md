# How sensitive is the same-donor comparison to the proximity threshold?

This is an **exploratory reanalysis of the existing three-second outcomes**, not a new experiment. The thresholds and results were already examined before the audit protocol was written. All comparisons use the same donor controls for three seconds, followed by replanning with matched random draws. Each pair of outcomes compares the donor prefix with the other prefix; the recorded position and heading differences are measured at the handoff.

| Position and heading threshold | Directed cases | Source pairs | Both finish | Donor prefix only | Other prefix only | Neither |
|---|---:|---:|---:|---:|---:|---:|
| ≤2 m and ≤30° | 216 | 117 | 126 | 64 | 11 | 15 |
| ≤0.25 m and ≤5° | 129 | 69 | 90 | 35 | 2 | 2 |
| ≤0.10 m and ≤5° | 7 | 5 | 3 | 3 | 0 | 1 |

The middle row has 51 cases from Desert 1, 60 from Summer 5, 14 from Summer 7, none from Winter 3 and four from Winter 5. Of its 129 directed cases, 64 use Standard donors whose three-second controls match the starting reference and 65 use Once donors whose controls do not. Thus proximity and the reference/source relationship remain confounded. The very tight row has only seven cases.

| Donor at ≤0.25 m and ≤5° | Cases | Both finish | Donor prefix only | Other prefix only | Neither |
|---|---:|---:|---:|---:|---:|
| Standard; matches reference | 64 | 43 | 21 | 0 | 0 |
| Once; differs from reference | 65 | 47 | 14 | 2 | 2 |

The descriptive asymmetry appears in both donor groups, but controller and reference agreement coincide, and these are post-hoc, dependent subsets. This split does not isolate either effect.

![Exploratory proximity sensitivity](../../../../results/research/acg-followup/proximity/proximity.png)

The rows are nested and share observations. They do not provide new independent evidence or a population confidence interval; no significance test was performed. Position and heading do not establish identical speed, wheel contact, checkpoint state or hidden physics state. The tighter thresholds were selected after results were available and must not be presented as a prospective confirmation.

[Protocol](PROTOCOL.md) · [Numerical summary](../../../../results/research/acg-followup/proximity/summary.json) · [Vector figure](../../../../results/research/acg-followup/proximity/proximity.pdf)

From the repository root, run:

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
.venv/bin/python tools/acg_proximity_audit.py
.venv/bin/python -m pytest -q tests/test_acg_proximity_audit.py
```

Use `--write` on the audit command only when intentionally regenerating the outputs. The script validates the one-to-one join, outcome directions, original 2 m/30° counts, track identities and reference-match ledger. The summary hashes all three source files, the audit script and protocol, and records the Python and Matplotlib versions. It reads reduced ledgers and never runs the game or accesses recordings. Reproduction of the figure bytes is environment-dependent; the tested environment used Python 3.12.3 and Matplotlib 3.11.2.

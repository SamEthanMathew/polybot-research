# End of day · 17 December 2026

The [author PDF](paper.pdf), [report](results-report.pdf), [numerical archive](replication.zip) and [review](review.md) cover only completed results. [Commit c266ad8](https://github.com/SamEthanMathew/polybot-research/commit/c266ad84d6dd7190b2991ede1cf886a698a361ee) is the public edition in `docs/paper/acg2027/dec17` on `origin/acg-2027-paper`. Its separate checkout is `../poly-bot-acg-paper` relative to the original repository root. The working branch `chaos-horizon` stays at `81522d3`. Its uncommitted local evidence, scripts and internal materials are separate from the public snapshot.

## Work in progress

The original controllers check the Git revision, study plans and source hashes again after finishing. Keep the original working tree at `81522d3` and leave the pinned files unchanged while they run. These are ongoing local processes on tmux socket `acg-plus`. No future session or notification is scheduled.

| Session | Scope | Completion check |
|---|---|---|
| `transfer` | 110 shorter searches over eleven tracks | `transfer_check.json` after all jobs validate |
| `horizon` | Twelve fixed cuts on 202 laps including six controls | `horizon.json` after all cuts validate |
| `refined` | 84 changed first choices plus five duplicate controls | `refined.json` after verification |

Logs and exit codes are in `/tmp/poly-extra/<session>.log` and `.rc`. The scripts use `runs/research/acg-extension` for private records. Restore the recorded Node 24.11.1 path and use the project virtual environment. Check sessions and completion codes before reading results. Preserve all directions including unresolved or negative comparisons.

After each study validates, regenerate its summary separately. For the transfer experiment run `python tools/acg_transfer_repeat.py` under the unchanged baseline after the originals, check both repetitions, then `python tools/acg_penalty_export.py` and `python tools/acg_penalty_analysis.py --write`. The other summary commands are `python tools/acg_horizon_analysis.py --write` and `python tools/acg_refined_analysis.py --write`. The frozen plans specify all denominators, budgets and statistics. Keep additional results separate until an updated manuscript, figures and claims have been independently checked.

Use `python tools/acg_extension_package.py --snapshot` to reproduce today's author package. The longer-study mode will require manuscript integration, updated guides, a 12-page build and a fresh review after those studies finish. Do not overwrite the December GitHub snapshot or use its review for a later revision.

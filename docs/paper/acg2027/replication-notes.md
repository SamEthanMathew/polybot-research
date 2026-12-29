# Replicating the numerical results

**When Can Search Reuse a Fast Racing Replay?** · Sam Ethan Mathew · ACG 2027 author draft

This archive contains the evidence for an offline study in PolyTrack 0.6.3. The Python checks run on the included numeric data. They do not launch a game, contact a server, upload a run, or perform new searches. The review materials are local to the project. No public deposit is implied.

## Run the check

Extract into a new directory and run these commands from its root. The reference environment used CPython 3.12.3 on Linux x86-64. On a machine with the pinned libraries already installed, skip environment creation and installation. Only package installation may need a network connection.

```bash
sha256sum --check SHA256SUMS
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python tools/acg_verify.py --complete --strict
python -m pytest -q tests
```

The verifier regenerates the comparison tables, summaries, LaTeX tables and vector figures in a temporary directory. It checks the inputs and the main claims. Use `--complete` alone to allow a different local PDF renderer or compression library. A difference in figure bytes is then reported and all numerical checks still run. For the smallest check, Python and NumPy suffice.

```bash
python tools/acg_evidence.py --runs results/research/acg2027/runs.csv --check
```

## Follow a claim

- Start with [the 300 jobs](../../../results/research/acg2027/runs.csv). Read the [comparison definitions](../../../results/research/acg2027/README.md) for eligibility, shared controls, signs, uncertainty, original decisions and descriptive checks. The 255 contrasts include reused jobs. They are not independent replications.
- For the timing example on Summer 5, find `mech/bench/summer-5/g1-pulse-tube-seed11.json` and `checkpoint` in [the continuation records](../../../results/research/acg-audit/suffix.json). The unmodified start, tested output, crossing ticks, prefix hash and replacement outcomes are in that row. Use [the audit dictionary](../../../results/research/acg-audit/README.md) for units, denominators, analysis code and coverage.
- For the exception on Desert 1, see [every finishing offset](../../../results/research/acg-audit/offset_finishes.csv). The Multi output from seed 2 finishes in 25,110 ms with the +20 ms shift. The baseline was 25,139 ms and the unmodified search result was 25,048 ms. The other 69,359 attempts failed within the time allowance. The 14 rows include six intact controls, five fixed-editor finishes and three forward finishes.
- Follow the [matched scores and actual continuation outcomes](../../../results/research/acg-audit/match_cases.csv) on the same checkpoint states. The [subsets](../../../results/research/acg-audit/match_counts.csv) separate 161 distinct leads from the 28 on which the final successful pass still used the original starting lap. In the former group both scores select the same row. A lower cost than the starting time occurs in 157 cases under Single and 99 under tracking. Playing from that row yields no finishes. The scores were calculated retrospectively.
- Compare the [logged first passes](../../../results/research/acg-audit/initial.csv) with the [reconstruction](../../../results/research/acg-audit/first_replay.json) and its [per-track summaries](../../../results/research/acg-audit/first_replay_summary.csv). All 800 outcomes agree. Of the 111 tied finishes under Standard, 108 used the starting inputs exactly. Multi's agreement with Single was checked in the logs only.
- [Figure data and LaTeX](../../../docs/paper/acg2027/) correspond to the separate source ZIP. [The simulator-side programs](../../../tools/polysim/) document the implementation and provenance for inspection. No simulation is needed for these Python checks.

## Scope and access

The reduced records let a reader recalculate published statistics and display items, and check consistency of the reported replay outcomes. They cannot establish that a simulator produced those records independently of the original runs. Repeating game checks requires game and track files and the corresponding recordings. Recreating the parallel original searches can give different outcomes at a fixed seed. Private recordings, external game software, game assets, credentials and player names are excluded. Do not upload automated runs to a leaderboard.

The project uses the [PolyTrack TAS collection](https://github.com/nickita-khylkouski/polytrack-tas/tree/439b8e2900706a1cf65c934ca7898828f819648d). Thanks to its contributors and to Kodub for permission to use PolyTrack in research. The repository's software license is included in [LICENSE](../../../LICENSE). No rights to game content or third-party recordings are granted here.

OpenAI Codex assisted in preparing verification code, additional diagnostics, analysis scripts and documentation. Simulation measurements and the prespecified search decisions remain distinct from subsequent exploratory analyses.

"""Run numerical checks with the reduced distribution. Does not run the game."""

import argparse
import hashlib
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANALYSES = (
    "penalty_analysis",
    "split_analysis",
    "time_analysis",
    "weight_analysis",
    "progress_analysis",
    "horizon_analysis",
    "refined_analysis",
    "dec24",
    "exchange",
    "exchange_extensions",
    "exchange_review",
    "runtime_checks",
    "exchange_validation",
    "exchange_origin",
    "exchange_tables",
)


def run(*args):
    subprocess.run(args, cwd=ROOT, check=True)


def verify_files():
    checks = ROOT / "SHA256SUMS"
    if not checks.exists():
        assert (ROOT / ".git").exists(), "Missing bundle checksum file"
        return
    files = checks.read_text().splitlines()
    for line in files:
        expected, path = line.split("  ", 1)
        assert not Path(path).is_absolute() and ".." not in Path(path).parts
        assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == expected, path
    print("Verified", len(files), "files.", flush=True)


def main():
    if not __debug__:
        raise RuntimeError("Enable Python assertions to run this audit.")
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--tests", action="store_true", help="Also run the Python unit tests and Node synthetic tests.")
    cli.add_argument("--report", action="store_true", help="Also recompute the technical companion using pdfLaTeX.")
    cli.add_argument(
        "--figures", action="store_true", help="Also reproduce the vector files using the specified packages."
    )
    args = cli.parse_args()
    os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1")
    verify_files()
    for stem in ANALYSES:
        run(sys.executable, "tools/acg_" + stem + ".py")
    if args.figures:
        run(sys.executable, "tools/acg_exchange_figures.py")
    if args.report:
        run(sys.executable, "tools/acg_exchange_support.py")
    if args.tests:
        run(sys.executable, "-m", "pytest", "-q", "tests/test_acg_exchange.py", "tests/test_acg_review.py")
        run("node", "--test", "tests/test_acg_exchange.mjs", "tests/test_acg_review.mjs")
    print("All requested checks passed. No controls were replayed.")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
run_tests.py — Run the GeckoTools test suite with coverage.

Usage:
    python run_tests.py              # all tests + coverage
    python run_tests.py -k search    # only tests matching "search"
    python run_tests.py --no-cov     # skip coverage measurement
"""
import subprocess
import sys


def main() -> None:
    # Separate our own flag from pytest flags
    args = sys.argv[1:]
    skip_coverage = "--no-cov" in args
    if skip_coverage:
        args.remove("--no-cov")

    cmd = [sys.executable, "-m", "pytest", "tests/", "-v", "--tb=short"]

    if not skip_coverage:
        cmd += [
            "--cov=app",
            "--cov-report=term-missing",
            "--cov-report=html:htmlcov",
        ]

    cmd += args  # forward any extra pytest flags (e.g. -k, -x, --lf)

    print("=" * 60)
    print("Running: " + " ".join(cmd))
    print("=" * 60)

    result = subprocess.run(cmd)
    sys.exit(result.returncode)


if __name__ == "__main__":
    main()

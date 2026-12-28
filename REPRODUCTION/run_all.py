"""Reproduce tests and exploratory scores from a clean checkout."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    cmds = [
        [sys.executable, "-B", "-m", "unittest", "discover", "-s", "TESTS", "-v"],
        [sys.executable, "-B", "-m", "BACKTEST_ENGINE.run_exploratory"],
        [sys.executable, "-B", "REPRODUCTION/independent_e07.py"],
    ]
    for cmd in cmds:
        print("RUN", " ".join(cmd))
        subprocess.check_call(cmd, cwd=ROOT)


if __name__ == "__main__":
    main()

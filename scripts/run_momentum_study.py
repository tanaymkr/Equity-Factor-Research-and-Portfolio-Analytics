"""Momentum study on the Nifty 100 (see run_factor_study.py)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_factor_study import main

if __name__ == "__main__":
    raise SystemExit(main())

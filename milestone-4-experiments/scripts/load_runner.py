#!/usr/bin/env python3
"""Compatibility CLI forwarder pointing Milestone 4 scripts to the unified workload harness."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "milestone-3-prototype" / "scripts"))
import workload_harness

if __name__ == "__main__":
    workload_harness.main()

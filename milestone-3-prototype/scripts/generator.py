#!/usr/bin/env python3
"""Compatibility CLI forwarder for the unified NIDH synthetic workload harness."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import workload_harness

if __name__ == "__main__":
    workload_harness.main()

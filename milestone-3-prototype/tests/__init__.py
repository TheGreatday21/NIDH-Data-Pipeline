"""Configure import paths so stdlib tests run cleanly without editable installs."""

from pathlib import Path
import sys

M3_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = M3_ROOT.parent
for path in (
    M3_ROOT,
    M3_ROOT / "services" / "ingest-api",
    M3_ROOT / "services" / "processor",
    M3_ROOT / "services" / "read-api",
    M3_ROOT / "scripts",
    REPO_ROOT / "milestone-4-experiments" / "scripts",
):
    as_str = str(path)
    if as_str not in sys.path:
        sys.path.insert(0, as_str)

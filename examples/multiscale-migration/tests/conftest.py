"""Make this example's modules importable when tests run from GOS root."""

from pathlib import Path
import sys

EXAMPLE = Path(__file__).resolve().parents[1]
if str(EXAMPLE) not in sys.path:
    sys.path.insert(0, str(EXAMPLE))

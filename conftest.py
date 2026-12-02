"""Ensure `app`/`workers` are importable when running pytest from the repo root (no install needed)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

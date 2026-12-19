"""
Thin re-export layer for Power BI .pbip generator.
Single source of truth lives inside skills/viz-bi-excel/scripts/generate_pbip.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_PBIP_DIR = ROOT / "skills" / "viz-bi-excel" / "scripts"
if str(_PBIP_DIR) not in sys.path:
    sys.path.insert(0, str(_PBIP_DIR))

from generate_pbip import generate_pbip_project  # noqa: E402, F401

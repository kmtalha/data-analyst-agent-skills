"""
CLI wrapper for skills/viz-bi-excel/scripts/generate_pbip.py.
Usage: python scripts/generate_pbip.py --csv analysis/cleaned_data.csv --output analysis/powerbi --name Executive_Dashboard
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills" / "viz-bi-excel" / "scripts"))

from generate_pbip import main  # noqa: E402

if __name__ == "__main__":
    main()

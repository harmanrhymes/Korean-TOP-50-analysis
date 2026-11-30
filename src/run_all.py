"""Run the full pipeline (phases 1-6) in order:  python src/run_all.py"""
import runpy
from pathlib import Path

SRC = Path(__file__).resolve().parent
for script in ["run_phase1.py", "eda.py", "run_phase3.py", "figures_phase3.py", "run_phase4.py", "run_phase5.py", "run_phase6.py"]:
    print(f"\n=== {script} ===")
    runpy.run_path(str(SRC / script), run_name="__main__")

"""Run the whole pipeline in order: python run_all.py

Steps 1-5 need only numpy, pandas and matplotlib. Step 6 needs statsmodels and prophet; if
they are missing or blocked (e.g. by Windows Smart App Control), step 6 is skipped and should
be run with the Colab notebook in notebooks/.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEPS = [
    "01_extract_drees_ed_visits.py",
    "02_data_quality_checks.py",
    "03_descriptive_analysis.py",
    "04_capacity_parameters.py",
    "05_forecast_regression.py",
    "build_colab_notebook.py",
    "06_forecast_sarima_prophet.py",
    "build_report.py",
]


def libraries_available() -> bool:
    check = "import statsmodels.tsa.statespace.sarimax, prophet"
    return subprocess.run([sys.executable, "-c", check], capture_output=True).returncode == 0


if __name__ == "__main__":
    for step in STEPS:
        if step.startswith("06") and not libraries_available():
            print(f"\n=== {step}: skipped (statsmodels/prophet unavailable) - use the Colab notebook ===")
            continue
        if step == "build_report.py" and not (HERE.parent / "results" / "forecast_model_comparison.csv").exists():
            print(f"\n=== {step}: skipped (run step 6 first) ===")
            continue
        print(f"\n=== {step} ===", flush=True)
        subprocess.run([sys.executable, step], cwd=HERE, check=True)
    print("\nDone.")

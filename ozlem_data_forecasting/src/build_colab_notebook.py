"""Build notebooks/Group9_step6_SARIMA_Prophet_colab.ipynb.

The notebook is self-contained: it embeds the code (config.py, step 6) and the two input
files it needs, so it runs in Google Colab with "Runtime > Run all" and no file upload.
Re-run this script whenever config.py, step 6 or the inputs change.
"""
from __future__ import annotations

import json

import config as cfg

PROJECT = "Ozlem_Data_and_Forecasting"
EMBED = {
    "src/config.py": cfg.ROOT / "src" / "config.py",
    "src/06_forecast_sarima_prophet.py": cfg.ROOT / "src" / "06_forecast_sarima_prophet.py",
    "data/processed/idf_daily_ed_visits.csv": cfg.DAILY_FILE,
    "results/forecast_regression_by_horizon.csv": cfg.RESULTS / "forecast_regression_by_horizon.csv",
}


def markdown(text: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": text}


def code(text: str) -> dict:
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": text}


def main() -> None:
    cells = [
        markdown("# Group 9 – Step 6: SARIMA and Prophet benchmark\n"
                 "Benchmarks SARIMA and Prophet against the regression model and the seasonal naive "
                 "baseline on the 2023 test year (Île-de-France daily ED visits).\n\n"
                 "**How to run:** *Runtime → Run all*. No upload is needed: code and data are embedded "
                 "below. Running time is about 3–5 minutes. The last cell downloads the results as a zip file."),
        code("!pip install -q statsmodels prophet\n"
             f"import os\nfor folder in ['src', 'data/processed', 'results', 'figures']:\n"
             f"    os.makedirs('{PROJECT}/' + folder, exist_ok=True)"),
    ]
    for target, source in EMBED.items():
        cells.append(code(f"%%writefile {PROJECT}/{target}\n" + source.read_text(encoding="utf-8-sig")))
    cells += [
        code(f"%cd /content/{PROJECT}/src\n!python 06_forecast_sarima_prophet.py\n%cd /content"),
        code("import pandas as pd\nfrom IPython.display import Image, display\n"
             f"display(pd.read_csv('{PROJECT}/results/forecast_model_comparison.csv'))\n"
             f"display(Image('{PROJECT}/figures/fig6_model_comparison.png', width=900))"),
        code("import shutil\nfrom google.colab import files\n"
             f"for f in ['results/forecast_model_comparison.csv', 'results/sarima_model_selection.csv',\n"
             f"          'data/processed/forecasts_2023_sarima.csv', 'figures/fig6_model_comparison.png']:\n"
             f"    os.makedirs('step6_output/' + os.path.dirname(f), exist_ok=True)\n"
             f"    shutil.copy('{PROJECT}/' + f, 'step6_output/' + f)\n"
             "shutil.make_archive('step6_output', 'zip', 'step6_output')\n"
             "files.download('step6_output.zip')"),
    ]
    notebook = {"nbformat": 4, "nbformat_minor": 5,
                "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3"},
                             "colab": {"provenance": []}},
                "cells": cells}
    path = cfg.ROOT / "notebooks" / "Group9_step6_SARIMA_Prophet_colab.ipynb"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(notebook, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {path.relative_to(cfg.ROOT)}")


if __name__ == "__main__":
    main()

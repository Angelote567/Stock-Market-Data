from __future__ import annotations
from pathlib import Path
import sys

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import os
from dotenv import load_dotenv

# Carga .env desde la raíz del proyecto
load_dotenv(PROJECT_ROOT / ".env")

import subprocess
import time

from monitoring.logger import get_logger

STEPS = [
    ["python", "ingestion/ingest_prices.py", "--years", "15"],
    ["python", "ingestion/ingest_macro.py", "--years", "15"],
    ["python", "ingestion/ingest_company_info.py", "--years", "15"],
    ["python", "staging/transform_prices.py", "--force"],
    ["python", "warehouse/load_fact_tables.py", "--recreate"],
    ["python", "monitoring/data_quality.py"],
    ["python", "warehouse/export_for_dashboard.py"],
]

# Execute first step and log output
def run_step(cmd: list[str], logger) -> None:
    logger.info(f"Running: {' '.join(cmd)}")
    start = time.time()

    # Makes sure the command runs in the project root
    res = subprocess.run(
        cmd,
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        env=os.environ.copy(),
    )

    # Log results
    elapsed = time.time() - start
    logger.info(f"Finished in {elapsed:.2f}s: {' '.join(cmd)}")

    if res.stdout.strip():
        logger.info(f"STDOUT:\n{res.stdout}")
    if res.stderr.strip():
        logger.warning(f"STDERR:\n{res.stderr}")

    if res.returncode != 0:
        raise RuntimeError(f"Step failed ({res.returncode}): {' '.join(cmd)}")


def main() -> int:
    logger = get_logger("daily_pipeline")

    logger.info("DAILY PIPELINE START")
    try:
        for cmd in STEPS:
            run_step(cmd, logger)
        logger.info("DAILY PIPELINE SUCCESS")
        return 0
    except Exception as e:
        logger.error(f"DAILY PIPELINE FAILED: {e}")
        return 1

if __name__ == "__main__":
    raise SystemExit(main())

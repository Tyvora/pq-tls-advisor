"""
Unified JSON writer for all experiments.
Writes both raw and summary results with consistent metadata.
"""

import json
from datetime import datetime
from pathlib import Path

from .docker_helpers import IMAGE, BASE_IMAGE

RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"


def _metadata(experiment: str, mitigation: str, iterations: int, network: dict) -> dict:
    return {
        "experiment":  experiment,
        "mitigation":  mitigation,
        "timestamp":   datetime.now().isoformat(),
        "iterations":  iterations,
        "network":     network,
        "docker_image": f"{IMAGE} (from {BASE_IMAGE})",
    }


def save_results(
    experiment: str,
    mitigation: str,
    raw_data:   dict,
    summary:    dict,
    iterations: int,
    network:    dict,
):
    meta = _metadata(experiment, mitigation, iterations, network)

    raw_path     = RESULTS_DIR / "raw"     / experiment / f"{mitigation}.json"
    summary_path = RESULTS_DIR / "summary" / experiment / f"{mitigation}.json"

    raw_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.parent.mkdir(parents=True, exist_ok=True)

    with open(raw_path, "w", encoding="utf-8") as f:
        json.dump({**meta, "raw": raw_data}, f, indent=2)

    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump({**meta, "summary": summary}, f, indent=2)

    print(f"  [saved] raw     -> {raw_path}")
    print(f"  [saved] summary -> {summary_path}")

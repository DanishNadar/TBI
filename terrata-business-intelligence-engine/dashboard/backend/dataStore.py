# Read-only access to the exported API documents in outputs/api. The backend never imports the modeling pipeline: it serves whatever the last pipeline run exported, so the dashboard and future Terrata consumers depend only on the JSON contracts.

from __future__ import annotations

import csv
import json
import os
import re
from functools import lru_cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
API_DIR = Path(os.environ.get("OPPORTUNITY_API_DIR", REPO_ROOT / "outputs" / "api"))
METRICS_DIR = Path(os.environ.get("OPPORTUNITY_METRICS_DIR", REPO_ROOT / "outputs" / "metrics"))
TABLES_DIR = REPO_ROOT / "outputs" / "tables"
REPORTS_DIR = REPO_ROOT / "reports"
FIGURES_DIR = REPO_ROOT / "outputs" / "figures"
FRONTEND_DIST = REPO_ROOT / "dashboard" / "frontend" / "dist"

# Report file names are limited to the generated reports (no path traversal)
REPORT_NAME = re.compile(r"^(final_report|\d{2}_[a-z_]+)$")
STEP_LINE = re.compile(r"^=== \[(?P<stage>[A-Za-z]+)\] (?P<module>[\w.]+)")
FINISHED_LINE = re.compile(r"^Pipeline finished: (?P<steps>\d+) steps in (?P<seconds>\d+)s")


class MissingExport(RuntimeError):
    pass


@lru_cache(maxsize=None)
def document(name: str):
    path = API_DIR / f"{name}.json"
    if not path.exists():
        raise MissingExport(f"{path.name} not found; run `python -m opportunityEngine.pipeline` first")
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def meta() -> dict:
    current = document("meta")
    return {"schemaVersion": current["schemaVersion"], "engineVersion": current["engineVersion"], "generatedAt": current["generatedAt"],
            "analysisPeriod": current["analysisPeriod"]}


def _metric(name: str):
    path = METRICS_DIR / f"{name}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _fullRunLog() -> dict | None:
    # The last full run's step order and total duration, read from its console log.
    path = METRICS_DIR / "pipeline_full_run.log"
    if not path.exists():
        return None
    steps, total = [], None
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if match := STEP_LINE.match(line):
            steps.append({"stage": match["stage"], "module": match["module"]})
        elif match := FINISHED_LINE.match(line):
            total = {"steps": int(match["steps"]), "seconds": int(match["seconds"])}
    return {"steps": steps, "finished": total}


@lru_cache(maxsize=1)
def pipelineBundle() -> dict:
    # Saved metadata from completed pipeline runs. Nothing here re-runs or retrains anything.
    cleaningLog = None
    if (TABLES_DIR / "cleaning_log.csv").exists():
        with open(TABLES_DIR / "cleaning_log.csv", encoding="utf-8", newline="") as handle:
            cleaningLog = list(csv.DictReader(handle))
    return {
        "rawProfile": _metric("rawProfile"),
        "cleaningSummary": _metric("cleaningSummary"),
        "cleaningLog": cleaningLog,
        "validation": _metric("dataValidation"),
        "externalCoverage": _metric("externalDataCoverage"),
        "runHistory": _metric("pipelineRunHistory") or [],
        "fullRun": _fullRunLog(),
    }


def reportText(name: str) -> str:
    if not REPORT_NAME.match(name):
        raise MissingExport(f"Unknown report {name}")
    path = REPORTS_DIR / f"{name}.md"
    if not path.exists():
        raise MissingExport(f"Report {name} not found; run the reports stage")
    return path.read_text(encoding="utf-8")


def reportNames() -> list[str]:
    return sorted(path.stem for path in REPORTS_DIR.glob("*.md") if REPORT_NAME.match(path.stem)) if REPORTS_DIR.exists() else []


def reload() -> None:
    document.cache_clear()
    pipelineBundle.cache_clear()

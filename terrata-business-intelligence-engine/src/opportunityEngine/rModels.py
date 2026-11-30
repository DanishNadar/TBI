# Bridge to the R model scripts in R/: Python writes their inputs, runs Rscript, and reads what the models produced.

from __future__ import annotations

import glob
import json
import os
import shutil
import subprocess

import pandas as pd

from opportunityEngine.config import OUTPUT_DIR, PATHS, REPO_ROOT
from opportunityEngine.features.customerFeatures import FEATURE_GROUPS

R_INPUTS = PATHS["features"] / "r"
R_RESULTS = OUTPUT_DIR / "r"


def rscriptPath() -> str:
    # RSCRIPT wins, then PATH, then the default Windows install folders
    candidates = [os.environ.get("RSCRIPT"), shutil.which("Rscript")]
    candidates += sorted(glob.glob(os.path.expanduser("~/AppData/Local/Programs/R/R-*/bin/Rscript.exe")), reverse=True)
    candidates += sorted(glob.glob("C:/Program Files/R/R-*/bin/Rscript.exe"), reverse=True)
    for candidate in candidates:
        if candidate and os.path.exists(candidate):
            return candidate
    raise FileNotFoundError("Rscript was not found; install R 4.x or set the RSCRIPT environment variable")


def runR(script: str) -> None:
    print(f"Running R/{script}", flush=True)
    subprocess.run([rscriptPath(), str(REPO_ROOT / "R" / script)], cwd=REPO_ROOT, check=True)


def writeInput(frame: pd.DataFrame, name: str) -> None:
    R_INPUTS.mkdir(parents=True, exist_ok=True)
    frame.to_csv(R_INPUTS / name, index=False)


def writeFeatureGroups() -> None:
    R_INPUTS.mkdir(parents=True, exist_ok=True)
    (R_INPUTS / "featureGroups.json").write_text(json.dumps(FEATURE_GROUPS, indent=2), encoding="utf-8")


def writeSnapshots(prefix: str, snapshots: dict[str, pd.DataFrame]) -> None:
    writeFeatureGroups()
    for split, frame in snapshots.items():
        writeInput(frame, f"{prefix}_{split}.csv")


def result(task: str, name: str):
    with open(R_RESULTS / task / f"{name}.json", encoding="utf-8") as handle:
        return json.load(handle)


def resultFrame(task: str, name: str) -> pd.DataFrame:
    return pd.read_csv(R_RESULTS / task / f"{name}.csv")

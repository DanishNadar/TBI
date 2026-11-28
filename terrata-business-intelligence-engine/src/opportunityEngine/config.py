# Central paths, YAML configuration, and reproducibility settings.

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = REPO_ROOT / "config"
DATA_DIR = REPO_ROOT / "data"
OUTPUT_DIR = REPO_ROOT / "outputs"

PATHS = {
    "raw": DATA_DIR / "raw",
    "interim": DATA_DIR / "interim",
    "processed": DATA_DIR / "processed",
    "features": DATA_DIR / "features",
    "external": DATA_DIR / "external",
    "figures": OUTPUT_DIR / "figures",
    "tables": OUTPUT_DIR / "tables",
    "metrics": OUTPUT_DIR / "metrics",
    "models": OUTPUT_DIR / "models",
    "predictions": OUTPUT_DIR / "predictions",
    "recommendations": OUTPUT_DIR / "recommendations",
    "api": OUTPUT_DIR / "api",
    "experiments": REPO_ROOT / "experiments",
}

ENGINE_VERSION = "1.0.0"


@lru_cache(maxsize=None)
def loadConfig(name: str) -> dict[str, Any]:
    # Load config/<name>.yaml once per process.
    with open(CONFIG_DIR / f"{name}.yaml", encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def repoPath(relative: str) -> Path:
    return REPO_ROOT / relative


def randomSeed() -> int:
    return int(loadConfig("models")["randomSeed"])


def setSeeds() -> int:
    seed = randomSeed()
    np.random.seed(seed)
    return seed


def ensureDirs() -> None:
    for path in PATHS.values():
        path.mkdir(parents=True, exist_ok=True)


# Frames are stored as pickles: pyarrow has no Windows-ARM64 wheel, and pickles keep dtypes exactly.
def saveFrame(frame: pd.DataFrame, stage: str, name: str) -> Path:
    path = PATHS[stage] / f"{name}.pkl"
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_pickle(path)
    return path


def loadFrame(stage: str, name: str) -> pd.DataFrame:
    path = PATHS[stage] / f"{name}.pkl"
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing; run the stage that produces it first (see README).")
    return pd.read_pickle(path)


def saveTable(frame: pd.DataFrame, name: str, index: bool = False) -> Path:
    path = PATHS["tables"] / f"{name}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=index)
    return path


def _jsonDefault(value: Any) -> Any:
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return None if np.isnan(value) else float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, (pd.Timestamp,)):
        return value.isoformat()
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, Path):
        return str(value.relative_to(REPO_ROOT)) if value.is_relative_to(REPO_ROOT) else str(value)
    raise TypeError(f"Not JSON serializable: {type(value)}")


def _cleanFloats(value: Any) -> Any:
    # Replace NaN/inf with None so the JSON stays standards-compliant.
    if isinstance(value, float) and not np.isfinite(value):
        return None
    if isinstance(value, dict):
        return {key: _cleanFloats(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_cleanFloats(item) for item in value]
    return value


def saveJson(payload: Any, stage: str, name: str) -> Path:
    path = PATHS[stage] / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(_cleanFloats(payload), handle, indent=2, default=_jsonDefault)
    return path


def loadJson(stage: str, name: str) -> Any:
    with open(PATHS[stage] / f"{name}.json", encoding="utf-8") as handle:
        return json.load(handle)

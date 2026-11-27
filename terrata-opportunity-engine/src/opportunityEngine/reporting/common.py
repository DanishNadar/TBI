# Markdown helpers for reports generated from pipeline outputs (no hand-entered numbers).

from __future__ import annotations

import json

import pandas as pd

from opportunityEngine.config import PATHS, REPO_ROOT, loadJson

REPORT_DIR = REPO_ROOT / "reports"


def catalog() -> dict:
    return json.loads((PATHS["figures"] / "figureCatalog.json").read_text(encoding="utf-8"))


def figure(name: str, prefix: str = "../outputs/figures") -> str:
    entry = catalog()[name]
    return (f"![{entry['title']}]({prefix}/{name}.png)\n\n"
            f"*Figure: {entry['title']}.* {entry['interpretation']} **Business relevance:** {entry['businessRelevance']}\n")


def table(frame: pd.DataFrame, formats: dict | None = None, index: bool = False) -> str:
    formats = formats or {}
    frame = frame.reset_index() if index else frame.copy()
    for column, fmt in formats.items():
        if column in frame:
            frame[column] = frame[column].map(lambda value: "—" if pd.isna(value) else fmt.format(value))
    header = "| " + " | ".join(str(column) for column in frame.columns) + " |"
    divider = "|" + "|".join("---" for _ in frame.columns) + "|"
    rows = ["| " + " | ".join(str(value).replace("|", "/") for value in row) + " |" for row in frame.itertuples(index=False)]
    return "\n".join([header, divider, *rows]) + "\n"


def usd(value: float, digits: int = 0) -> str:
    if abs(value) >= 1e6:
        return f"${value / 1e6:.2f}M"
    return f"${value:,.{digits}f}"


def pct(value: float, digits: int = 1) -> str:
    return f"{value * 100:.{digits}f}%"


def metrics(name: str) -> dict:
    return loadJson("metrics", name)


def readTable(name: str, **kwargs) -> pd.DataFrame:
    return pd.read_csv(PATHS["tables"] / f"{name}.csv", **kwargs)


def checklist(items: dict[str, str]) -> str:
    # The CSP 571 / DS 451 ten-point model explanation (purpose ... limitations).
    order = ["Purpose", "Inputs", "Statistical concept", "Methodology", "Training", "Evaluation", "Results", "Interpretation", "Business implications", "Limitations"]
    rows = [f"| {key} | {items[key]} |" for key in order]
    return "| Aspect | Description |\n|---|---|\n" + "\n".join(rows) + "\n"


def write(name: str, text: str) -> None:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (REPORT_DIR / name).write_text(text.strip() + "\n", encoding="utf-8")

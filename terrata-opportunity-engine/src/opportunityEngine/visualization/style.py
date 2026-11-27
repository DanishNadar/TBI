# Shared chart theme and figure export. Palette: the validated eight-slot categorical order (blue first, orange second), a single-hue blue sequential ramp, and a blue<->orange diverging pair with a gray midpoint. Every saved figure is written as PNG and SVG and registered in outputs/figures/figureCatalog.json with its interpretation, so reports and the dashboard read the same captions.

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

from opportunityEngine.config import PATHS  # noqa: E402

CATEGORICAL = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
BLUE, ORANGE, AQUA = CATEGORICAL[0], CATEGORICAL[1], CATEGORICAL[2]
SEQUENTIAL_BLUE = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
SEQUENTIAL_ORANGE = ["#fde3d6", "#f7b89b", "#f08a5f", "#eb6834", "#c2501c", "#8f3712"]
NEUTRAL_MID = "#f0efec"
MUTED = "#898781"
INK = "#0b0b0b"
INK_SECONDARY = "#52514e"
GRID = "#e1e0d9"
AXIS = "#c3c2b7"
SURFACE = "#fcfcfb"

blueRamp = LinearSegmentedColormap.from_list("blueRamp", SEQUENTIAL_BLUE)
diverging = LinearSegmentedColormap.from_list("blueOrange", [SEQUENTIAL_BLUE[-2], SEQUENTIAL_BLUE[2], NEUTRAL_MID, SEQUENTIAL_ORANGE[2], SEQUENTIAL_ORANGE[-2]])

CATALOG_PATH = PATHS["figures"] / "figureCatalog.json"


def applyTheme() -> None:
    plt.rcParams.update({
        "figure.facecolor": SURFACE,
        "axes.facecolor": SURFACE,
        "savefig.facecolor": SURFACE,
        "font.family": ["Segoe UI", "DejaVu Sans", "sans-serif"],
        "font.size": 10,
        "axes.titlesize": 12,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        "axes.labelsize": 10,
        "axes.labelcolor": INK_SECONDARY,
        "axes.edgecolor": AXIS,
        "axes.linewidth": 0.8,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "axes.axisbelow": True,
        "grid.color": GRID,
        "grid.linewidth": 0.6,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "xtick.labelcolor": INK_SECONDARY,
        "ytick.labelcolor": INK_SECONDARY,
        "legend.frameon": False,
        "legend.fontsize": 9,
        "lines.linewidth": 2,
        "axes.prop_cycle": plt.cycler(color=CATEGORICAL),
        "svg.fonttype": "none",
        # Dollar amounts appear in titles and captions, so mathtext parsing is off
        "text.parse_math": False,
    })


applyTheme()


def newFigure(width: float = 8.0, height: float = 4.5, ncols: int = 1, nrows: int = 1, **kwargs):
    return plt.subplots(nrows, ncols, figsize=(width, height), constrained_layout=True, **kwargs)


def _loadCatalog() -> dict:
    if CATALOG_PATH.exists():
        with open(CATALOG_PATH, encoding="utf-8") as handle:
            return json.load(handle)
    return {}


def saveFigure(figure, name: str, group: str, title: str, interpretation: str, businessRelevance: str) -> None:
    # Write PNG + SVG and register the caption in the figure catalog.
    PATHS["figures"].mkdir(parents=True, exist_ok=True)
    figure.savefig(PATHS["figures"] / f"{name}.png", dpi=160)
    figure.savefig(PATHS["figures"] / f"{name}.svg")
    plt.close(figure)
    catalog = _loadCatalog()
    catalog[name] = {"group": group, "title": title, "interpretation": interpretation, "businessRelevance": businessRelevance,
                     "png": f"outputs/figures/{name}.png", "svg": f"outputs/figures/{name}.svg"}
    with open(CATALOG_PATH, "w", encoding="utf-8") as handle:
        json.dump(dict(sorted(catalog.items())), handle, indent=2)


def formatUsd(value: float) -> str:
    if abs(value) >= 1e6:
        return f"${value / 1e6:.2f}M"
    if abs(value) >= 1e3:
        return f"${value / 1e3:.1f}k"
    return f"${value:,.0f}"


def usdAxis(axis, which: str = "y") -> None:
    formatter = matplotlib.ticker.FuncFormatter(lambda value, _: formatUsd(value))
    (axis.yaxis if which == "y" else axis.xaxis).set_major_formatter(formatter)

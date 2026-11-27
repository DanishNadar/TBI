# Static world choropleth from Natural Earth polygons (no GIS dependencies). Countries too small for the 1:110m polygons (Malta, Singapore, Bahrain, Hong Kong, Bermuda, Channel Islands) are drawn as markers at their label point so no market disappears.

from __future__ import annotations

import json

import numpy as np
import pandas as pd
from matplotlib.cm import ScalarMappable
from matplotlib.collections import PatchCollection
from matplotlib.colors import Normalize
from matplotlib.patches import Polygon

from opportunityEngine.config import loadConfig, repoPath
from opportunityEngine.data.countries import countryReference
from opportunityEngine.visualization.style import AXIS, MUTED, blueRamp


def loadCountryShapes() -> dict[str, list[np.ndarray]]:
    path = repoPath(loadConfig("datasets")["geography"]["countriesGeoJsonPath"])
    with open(path, encoding="utf-8") as handle:
        geojson = json.load(handle)
    shapes: dict[str, list[np.ndarray]] = {}
    for feature in geojson["features"]:
        properties = feature["properties"]
        iso3 = properties["ISO_A3"] if properties["ISO_A3"] != "-99" else properties["ADM0_A3"]
        geometry = feature["geometry"]
        polygons = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
        shapes[iso3] = [np.asarray(polygon[0]) for polygon in polygons]
    return shapes


def drawChoropleth(axis, values: pd.Series, label: str, logScale: bool = True, extent=(-130, 155, -45, 72)) -> None:
    # values: indexed by iso3. Countries without a value are drawn in the neutral fill.
    shapes = loadCountryShapes()
    plotted = np.log10(values.clip(lower=1)) if logScale else values
    norm = Normalize(vmin=plotted.min(), vmax=plotted.max())
    patches, colors, emptyPatches = [], [], []
    for iso3, polygons in shapes.items():
        for polygon in polygons:
            patch = Polygon(polygon, closed=True)
            if iso3 in plotted.index:
                patches.append(patch)
                colors.append(blueRamp(norm(plotted[iso3])))
            else:
                emptyPatches.append(patch)
    axis.add_collection(PatchCollection(emptyPatches, facecolor="#ecebe6", edgecolor="#ffffff", linewidth=0.3))
    axis.add_collection(PatchCollection(patches, facecolor=colors, edgecolor="#ffffff", linewidth=0.4))
    reference = countryReference().dropna(subset=["iso3"]).set_index("iso3")
    small = [iso for iso in plotted.index if iso not in shapes and iso in reference.index]
    for iso3 in small:
        axis.scatter(reference.loc[iso3, "lng"], reference.loc[iso3, "lat"], s=40, color=blueRamp(norm(plotted[iso3])), edgecolor="#ffffff", linewidth=1.2, zorder=3)
    axis.set_xlim(extent[0], extent[1])
    axis.set_ylim(extent[2], extent[3])
    axis.set_aspect("equal")
    axis.grid(False)
    for spine in axis.spines.values():
        spine.set_visible(False)
    axis.set_xticks([])
    axis.set_yticks([])
    mappable = axis.figure.colorbar(ScalarMappable(norm=norm, cmap=blueRamp), ax=axis, shrink=0.6, pad=0.01)
    if logScale:
        ticks = np.arange(np.ceil(norm.vmin), np.floor(norm.vmax) + 1)
        mappable.set_ticks(ticks)
        mappable.set_ticklabels([f"£{10 ** tick:,.0f}" for tick in ticks])
    mappable.set_label(label, color=MUTED)
    mappable.outline.set_edgecolor(AXIS)

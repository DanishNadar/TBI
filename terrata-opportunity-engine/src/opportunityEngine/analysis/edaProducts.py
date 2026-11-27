# Product EDA: popularity, revenue, basket composition, co-purchase, concentration, seasonality.

from __future__ import annotations

from itertools import combinations

import numpy as np
import pandas as pd

from opportunityEngine.config import loadFrame, saveJson, saveTable
from opportunityEngine.visualization.style import BLUE, ORANGE, blueRamp, diverging, newFigure, poundsAxis, saveFigure


def shorten(text: str, limit: int = 30) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


def productSummary(sales: pd.DataFrame) -> pd.DataFrame:
    summary = sales.groupby(["stockCode", "description", "category"]).agg(
        revenue=("revenue", "sum"), units=("quantity", "sum"), invoices=("invoice", "nunique"), customers=("customerId", "nunique"),
        medianPrice=("price", "median"),
    ).reset_index().sort_values("revenue", ascending=False)
    return summary


def plotTopProducts(summary: pd.DataFrame) -> None:
    byRevenue = summary.head(15)
    byReach = summary.sort_values("customers", ascending=False).head(15)
    figure, (left, right) = newFigure(13, 5.5, ncols=2)
    left.barh([shorten(text) for text in byRevenue["description"][::-1]], byRevenue["revenue"][::-1], color=BLUE, height=0.6)
    poundsAxis(left, "x")
    left.set_title("Top 15 products by revenue")
    right.barh([shorten(text) for text in byReach["description"][::-1]], byReach["customers"][::-1], color=ORANGE, height=0.6)
    right.set_xlabel("Distinct customers")
    right.set_title("Top 15 products by customer reach")
    overlap = len(set(byRevenue["stockCode"]) & set(byReach["stockCode"]))
    saveFigure(figure, "prod_top_products", "Products", "Top products by revenue and by reach",
               f"{byRevenue['description'].iloc[0].title()} leads revenue; only {overlap} of the top-15 revenue products are also top-15 by customer reach, "
               "so a few items earn through large wholesale orders while others are bought by many customers in small amounts.",
               "Wide-reach products are natural entry points for cross-selling; high-revenue niche items suit targeted offers to the accounts that buy them.")


def basketStats(sales: pd.DataFrame) -> dict:
    baskets = sales.groupby("invoice").agg(items=("stockCode", "nunique"), revenue=("revenue", "sum"))
    figure, (left, right) = newFigure(11, 4, ncols=2)
    left.hist(baskets["items"].clip(upper=100), bins=50, color=BLUE)
    left.set_xlabel("Distinct products per invoice (capped at 100)")
    left.set_ylabel("Invoices")
    left.set_title("Basket size")
    share = sales.groupby("category")["revenue"].sum().sort_values()
    share = share / share.sum()
    right.barh(share.index.str.replace("_", " "), share.values * 100, color=BLUE, height=0.6)
    right.set_xlabel("Share of revenue (%)")
    right.set_title("Revenue by product category (keyword taxonomy)")
    saveFigure(figure, "prod_basket_composition", "Products", "Basket size and category mix",
               f"The median invoice holds {baskets['items'].median():.0f} distinct products (mean {baskets['items'].mean():.1f}); kitchen/dining and home decor are the largest categories "
               f"({share.get('kitchen_dining', 0):.0%} and {share.get('home_decor', 0):.0%} of revenue).",
               "Large mixed baskets mean co-purchase patterns are rich enough to support association-rule and collaborative-filtering recommendations.")
    return {"medianBasketItems": float(baskets["items"].median()), "meanBasketItems": float(baskets["items"].mean()), "categoryShare": share.round(4).to_dict()}


def coPurchaseMatrix(sales: pd.DataFrame, topCount: int = 15) -> pd.DataFrame:
    # Lift between the most frequently purchased products (invoice-level co-occurrence).
    invoiceCount = sales["invoice"].nunique()
    top = sales.groupby("stockCode")["invoice"].nunique().nlargest(topCount).index
    baskets = sales.loc[sales["stockCode"].isin(top)].groupby("invoice")["stockCode"].apply(lambda codes: sorted(set(codes)))
    pairCounts: dict[tuple[str, str], int] = {}
    for items in baskets:
        for pair in combinations(items, 2):
            pairCounts[pair] = pairCounts.get(pair, 0) + 1
    support = sales.loc[sales["stockCode"].isin(top)].groupby("stockCode")["invoice"].nunique() / invoiceCount
    lift = pd.DataFrame(np.nan, index=top, columns=top)
    for (first, second), count in pairCounts.items():
        value = (count / invoiceCount) / (support[first] * support[second])
        lift.loc[first, second] = lift.loc[second, first] = value
    return lift


def plotCoPurchase(sales: pd.DataFrame) -> dict:
    lift = coPurchaseMatrix(sales)
    names = sales.drop_duplicates("stockCode").set_index("stockCode")["description"]
    labels = [shorten(names[code], 26) for code in lift.index]
    figure, axis = newFigure(10, 8.5)
    logLift = np.log2(lift.to_numpy(dtype=float))
    bound = np.nanmax(np.abs(logLift))
    colormap = diverging.copy()
    colormap.set_bad("#fcfcfb")
    image = axis.imshow(np.ma.masked_invalid(logLift), cmap=colormap, vmin=-bound, vmax=bound)
    axis.set_xticks(range(len(labels)), labels, rotation=60, ha="right", fontsize=8)
    axis.set_yticks(range(len(labels)), labels, fontsize=8)
    axis.grid(False)
    colorbar = figure.colorbar(image, ax=axis, shrink=0.7)
    colorbar.set_label("log2(lift): >0 bought together more than chance")
    axis.set_title("Co-purchase lift among the 15 most frequent products")
    pairs = lift.where(np.triu(np.ones(lift.shape, dtype=bool), 1)).stack().sort_values(ascending=False)
    best = pairs.index[0]
    saveFigure(figure, "prod_copurchase_heatmap", "Products", "Co-purchase lift heatmap",
               f"The strongest pair is {names[best[0]].title()} with {names[best[1]].title()} (lift {pairs.iloc[0]:.1f}): bought together {pairs.iloc[0]:.1f}x more often than if independent. "
               "Colour variants of the same design (for example jumbo bags, hanging hearts) cluster together.",
               "Same-design variants are the safest cross-sell: customers who buy one colour often add another.")
    return {"topLiftPairs": [{"first": names[a], "second": names[b], "lift": float(value)} for (a, b), value in pairs.head(10).items()]}


def plotCategorySeasonality(sales: pd.DataFrame) -> dict:
    frame = sales.loc[sales["invoiceMonth"] < "2011-12-01"]
    monthly = frame.pivot_table(index="category", columns=frame["invoiceMonth"].dt.month, values="revenue", aggfunc="sum")
    # Index each category's month against its own average month (100 = typical)
    index = monthly.div(monthly.mean(axis=1), axis=0) * 100
    index = index.loc[index.max(axis=1).sort_values(ascending=False).index]
    figure, axis = newFigure(10, 5)
    image = axis.imshow(index.to_numpy(), cmap=blueRamp, aspect="auto")
    axis.set_xticks(range(12), ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])
    axis.set_yticks(range(len(index)), index.index.str.replace("_", " "))
    axis.grid(False)
    colorbar = figure.colorbar(image, ax=axis, shrink=0.8)
    colorbar.set_label("Revenue index (category's average month = 100)")
    axis.set_title("Category seasonality (both years combined)")
    seasonalPeak = index.loc["seasonal"].idxmax()
    saveFigure(figure, "prod_category_seasonality", "Products", "Seasonality by product category",
               f"Seasonal (Christmas) goods peak in month {seasonalPeak} at {index.loc['seasonal'].max():.0f}% of their average month; lighting, textiles (hot-water bottles) and "
               "toys also rise in autumn, while garden items peak in spring and summer.",
               "Recommendations and stock planning should be season-aware: suggest Christmas lines from August, garden lines in spring.")
    return {"categoryPeakMonth": index.idxmax(axis=1).to_dict(), "categoryPeakIndex": index.max(axis=1).round(1).to_dict()}


def run() -> dict:
    sales = loadFrame("processed", "salesLines")
    summary = productSummary(sales)
    saveTable(summary.head(500), "eda_product_summary_top500")
    cumulative = summary["revenue"].cumsum() / summary["revenue"].sum()
    findings = {
        "products": int(len(summary)),
        "productsFor80PctRevenue": int((cumulative <= 0.8).sum() + 1),
        "shareOfProductsFor80PctRevenue": float(((cumulative <= 0.8).sum() + 1) / len(summary)),
        "topProduct": summary["description"].iloc[0],
    }
    plotTopProducts(summary)
    findings.update(basketStats(sales))
    findings.update(plotCoPurchase(sales))
    findings.update(plotCategorySeasonality(sales))
    saveJson(findings, "metrics", "edaProducts")
    return findings


if __name__ == "__main__":
    # Run through the canonical module path so pickled objects reference it, not __main__
    import importlib

    importlib.import_module("opportunityEngine.analysis.edaProducts").run()

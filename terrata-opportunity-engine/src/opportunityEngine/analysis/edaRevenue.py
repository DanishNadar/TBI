# Revenue EDA: monthly trend, order value, concentration, seasonality, returns, and country mix.

from __future__ import annotations

import pandas as pd

from opportunityEngine.analysis.common import PARTIAL_MONTH, giniCoefficient, lorenzCurve, topShare
from opportunityEngine.config import loadFrame, saveJson, saveTable
from opportunityEngine.visualization.style import BLUE, MUTED, ORANGE, formatPounds, newFigure, poundsAxis, saveFigure


def monthlySummary(sales: pd.DataFrame, orders: pd.DataFrame) -> pd.DataFrame:
    monthly = sales.groupby("invoiceMonth").agg(revenue=("revenue", "sum"), invoices=("invoice", "nunique"))
    orderMonth = orders.assign(month=orders["invoiceDate"].dt.to_period("M").dt.to_timestamp())
    monthly["customerOrderValueMedian"] = orderMonth.groupby("month")["revenue"].median()
    monthly["customerOrderValueMean"] = orderMonth.groupby("month")["revenue"].mean()
    monthly["activeCustomers"] = orderMonth.groupby("month")["customerId"].nunique()
    monthly["isPartial"] = monthly.index == PARTIAL_MONTH
    return monthly


def plotMonthly(monthly: pd.DataFrame) -> None:
    full = monthly.loc[~monthly["isPartial"]]
    figure, (top, bottom) = newFigure(10, 6.5, nrows=2, sharex=True)
    top.plot(full.index, full["revenue"], color=BLUE, marker="o", markersize=4)
    partial = monthly.loc[monthly["isPartial"]]
    top.scatter(partial.index, partial["revenue"], color=MUTED, zorder=3, label="Dec 2011 (9 days only)")
    top.legend(loc="upper left")
    poundsAxis(top)
    top.set_ylabel("Net merchandise revenue")
    top.set_title("Monthly revenue, Dec 2009 - Dec 2011")
    bottom.plot(full.index, full["customerOrderValueMedian"], color=ORANGE, marker="o", markersize=4)
    poundsAxis(bottom)
    bottom.set_ylabel("Median order value")
    bottom.set_title("Median order value (identified customers)")
    peak = full["revenue"].idxmax()
    saveFigure(figure, "rev_monthly_trend", "Revenue", "Monthly revenue and median order value",
               f"Revenue peaks in {peak:%B %Y} at {formatPounds(full['revenue'].max())}; every year ramps from September to November ahead of Christmas. "
               f"Median order value stays in a narrow band ({formatPounds(full['customerOrderValueMedian'].min())}-{formatPounds(full['customerOrderValueMedian'].max())}), "
               "so the autumn peak comes from more orders rather than larger ones.",
               "Retention and cross-sell campaigns should be timed for late summer, before the autumn order wave.")


def plotSeasonality(monthly: pd.DataFrame) -> dict:
    full = monthly.loc[~monthly["isPartial"]].copy()
    full["year"] = full.index.year
    full["month"] = full.index.month
    pivot = full.pivot_table(index="month", columns="year", values="revenue")
    figure, axis = newFigure(9, 4.2)
    for color, year in zip([MUTED, ORANGE], [2010, 2011]):
        if year in pivot:
            axis.plot(pivot.index, pivot[year], color=color, marker="o", markersize=4, label=str(year))
    axis.set_xticks(range(1, 13), ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])
    poundsAxis(axis)
    axis.set_ylabel("Revenue")
    axis.legend()
    axis.set_title("Same month, two years: revenue by calendar month")
    growth = (pivot[2011] / pivot[2010] - 1).dropna()
    saveFigure(figure, "rev_seasonality_yoy", "Revenue", "Seasonality: 2010 versus 2011 by calendar month",
               f"Months Jan-Nov 2011 vs 2010: median year-over-year change {growth.median():+.1%} (range {growth.min():+.1%} to {growth.max():+.1%}). "
               "The seasonal shape repeats almost exactly, which makes calendar month a reliable feature.",
               "Demand forecasts must model seasonality explicitly; comparing November with June would mislead.")
    return {"yoyGrowthByMonth": growth.round(4).to_dict()}


def plotConcentration(sales: pd.DataFrame) -> dict:
    customerRevenue = sales.loc[sales["hasCustomer"]].groupby("customerId")["revenue"].sum()
    productRevenue = sales.groupby("stockCode")["revenue"].sum()
    figure, axis = newFigure(6.5, 5)
    for values, color, label in [(customerRevenue, BLUE, "Customers"), (productRevenue, ORANGE, "Products")]:
        share, cumulative = lorenzCurve(values)
        axis.plot(share * 100, cumulative * 100, color=color, label=f"{label} (Gini {giniCoefficient(values):.2f})")
    axis.plot([0, 100], [0, 100], color=MUTED, linestyle="--", linewidth=1, label="Equal shares")
    axis.set_xlabel("Top X% of customers / products")
    axis.set_ylabel("Share of revenue (%)")
    axis.legend(loc="lower right")
    axis.set_title("Revenue concentration (largest first)")
    findings = {
        "customerTop10Share": topShare(customerRevenue, 0.10),
        "customerTop20Share": topShare(customerRevenue, 0.20),
        "productTop10Share": topShare(productRevenue, 0.10),
        "productTop20Share": topShare(productRevenue, 0.20),
        "customerGini": giniCoefficient(customerRevenue),
        "productGini": giniCoefficient(productRevenue),
    }
    saveFigure(figure, "rev_concentration_lorenz", "Revenue", "Revenue concentration across customers and products",
               f"The top 10% of customers generate {findings['customerTop10Share']:.0%} of identified revenue and the top 20% generate {findings['customerTop20Share']:.0%}; "
               f"the top 20% of products generate {findings['productTop20Share']:.0%}.",
               "Losing a few high-value accounts would materially cut revenue, so retention efforts should be ranked by value at risk.")
    return findings


def plotCountryContribution(sales: pd.DataFrame) -> pd.DataFrame:
    byCountry = sales.groupby("countryName")["revenue"].sum().sort_values(ascending=False)
    share = byCountry / byCountry.sum()
    nonUk = byCountry.drop("United Kingdom").head(12)
    figure, (left, right) = newFigure(11, 4.5, ncols=2, gridspec_kw={"width_ratios": [1, 2.2]})
    left.bar(["United Kingdom", "All other countries"], [byCountry["United Kingdom"], byCountry.drop("United Kingdom").sum()], color=[BLUE, ORANGE], width=0.6)
    poundsAxis(left)
    left.set_title("Home market vs export")
    right.barh(nonUk.index[::-1], nonUk.values[::-1], color=ORANGE, height=0.6)
    poundsAxis(right, "x")
    right.set_title("Top 12 non-UK countries by revenue")
    saveFigure(figure, "rev_country_contribution", "Revenue", "Revenue by country",
               f"The United Kingdom provides {share['United Kingdom']:.1%} of revenue. Among export markets, {nonUk.index[0]}, {nonUk.index[1]} and {nonUk.index[2]} lead, "
               f"together {nonUk.iloc[:3].sum() / byCountry.sum():.1%} of total revenue.",
               "Export markets are small individually but they are where geographic growth opportunities and country context can matter.")
    table = pd.DataFrame({"revenue": byCountry, "share": share})
    saveTable(table, "eda_revenue_by_country", index=True)
    return table


def plotReturnsByCategory(sales: pd.DataFrame, returns: pd.DataFrame) -> dict:
    # Categories follow the stock code's canonical description from the sales table
    categoryByCode = sales.drop_duplicates("stockCode").set_index("stockCode")["category"]
    returns = returns.assign(category=returns["stockCode"].map(categoryByCode).fillna("other"))
    rate = (returns.groupby("category")["returnValue"].sum() / sales.groupby("category")["revenue"].sum()).sort_values()
    figure, axis = newFigure(8, 4.2)
    axis.barh(rate.index.str.replace("_", " "), rate.values * 100, color=ORANGE, height=0.6)
    for position, value in enumerate(rate.values):
        axis.text(value * 100 + 0.05, position, f"{value:.1%}", va="center", fontsize=9)
    axis.set_xlabel("Returned value as % of sales value")
    axis.set_title("Return rate by product category")
    saveFigure(figure, "rev_returns_by_category", "Revenue", "Return rate by category",
               f"Return rates range from {rate.min():.1%} ({rate.idxmin().replace('_', ' ')}) to {rate.max():.1%} ({rate.idxmax().replace('_', ' ')}).",
               "Recommendations should avoid pushing categories with high return rates unless margins justify it.")
    return rate.round(4).to_dict()


def run() -> dict:
    sales = loadFrame("processed", "salesLines")
    orders = loadFrame("processed", "customerOrders")
    returns = loadFrame("processed", "returnLines")
    monthly = monthlySummary(sales, orders)
    saveTable(monthly, "eda_monthly_revenue", index=True)
    plotMonthly(monthly)
    findings = {
        "totalRevenue": float(sales["revenue"].sum()),
        "revenue2010Full": float(sales.loc[sales["invoiceDate"].dt.year == 2010, "revenue"].sum()),
        "revenue2011ToDec9": float(sales.loc[sales["invoiceDate"].dt.year == 2011, "revenue"].sum()),
        "medianOrderValue": float(orders["revenue"].median()),
        "meanOrderValue": float(orders["revenue"].mean()),
        "peakMonth": str(monthly.loc[~monthly["isPartial"], "revenue"].idxmax().date()),
    }
    findings.update(plotSeasonality(monthly))
    findings["concentration"] = plotConcentration(sales)
    countries = plotCountryContribution(sales)
    findings["ukRevenueShare"] = float(countries.loc["United Kingdom", "share"])
    findings["returnRateByCategory"] = plotReturnsByCategory(sales, returns)
    saveJson(findings, "metrics", "edaRevenue")
    return findings


if __name__ == "__main__":
    # Run through the canonical module path so pickled objects reference it, not __main__
    import importlib

    importlib.import_module("opportunityEngine.analysis.edaRevenue").run()

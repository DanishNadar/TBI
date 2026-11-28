# Cleaning pipeline: raw workbook rows -> sales lines, returns, and invoice-level orders. Each step records how many rows it touched so the cleaning report is generated from the run itself rather than written by hand. Raw rows are never modified in place.

from __future__ import annotations

import numpy as np
import pandas as pd

from opportunityEngine.config import loadConfig, saveFrame, saveJson, saveTable
from opportunityEngine.data.countries import normalizeCountries
from opportunityEngine.data.fxRates import convertToUsd
from opportunityEngine.data.ingest import loadRaw
from opportunityEngine.data.productCategories import categorizeProducts

KEY_COLUMNS = ["invoice", "stockCode", "description", "quantity", "invoiceDate", "price", "customerId", "country"]


class CleaningLog:
    # Ordered record of cleaning decisions and the rows each one affected.

    def __init__(self, startRows: int):
        self.steps: list[dict] = []
        self.currentRows = startRows

    def record(self, step: str, decision: str, affected: int, remaining: int, revenue: float | None = None) -> None:
        self.steps.append({
            "step": step,
            "decision": decision,
            "rowsAffected": int(affected),
            "rowsRemaining": int(remaining),
            "lineRevenueAffected": None if revenue is None else round(float(revenue), 2),
        })
        self.currentRows = remaining

    def toFrame(self) -> pd.DataFrame:
        return pd.DataFrame(self.steps)


def standardizeText(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.copy()
    frame["invoice"] = frame["invoice"].str.strip()
    frame["stockCode"] = frame["stockCode"].str.strip().str.upper()
    frame["description"] = frame["description"].str.strip().str.replace(r"\s+", " ", regex=True)
    frame["country"] = frame["country"].str.strip()
    frame["customerId"] = frame["customerId"].astype("Int64")
    return frame


def removeDuplicates(frame: pd.DataFrame, log: CleaningLog) -> pd.DataFrame:
    # Drop the December 2010 rows repeated across both sheets, then exact within-sheet repeats.
    firstSheet, secondSheet = frame["sourceSheet"].iloc[0], frame["sourceSheet"].iloc[-1]
    overlapStart = frame.loc[frame["sourceSheet"] == secondSheet, "invoiceDate"].min()
    inFirst = frame.loc[(frame["sourceSheet"] == firstSheet) & (frame["invoiceDate"] >= overlapStart), KEY_COLUMNS]
    secondOverlap = (frame["sourceSheet"] == secondSheet) & (frame["invoiceDate"] <= inFirst["invoiceDate"].max())
    inSecond = frame.loc[secondOverlap, KEY_COLUMNS]
    # Both sheets hold the same overlap rows; verify before dropping the second copy
    sortKey = ["invoice", "stockCode", "quantity", "price", "invoiceDate"]
    sameRows = inFirst.sort_values(sortKey).reset_index(drop=True).equals(inSecond.sort_values(sortKey).reset_index(drop=True))
    if not sameRows:
        raise ValueError("Sheet overlap rows differ; review before deduplicating")
    overlapRows = int(secondOverlap.sum())
    frame = frame.loc[~secondOverlap]
    log.record("sheet_overlap", "Removed rows repeated in both sheets (2010-12-01 to 2010-12-09 appears in each).", overlapRows, len(frame))
    within = frame.duplicated(KEY_COLUMNS, keep="first")
    revenue = (frame.loc[within, "quantity"] * frame.loc[within, "price"]).sum()
    frame = frame.loc[~within]
    log.record("exact_duplicates", "Removed exact repeated lines within a sheet (identical invoice, item, quantity, price, and timestamp).", int(within.sum()), len(frame), revenue)
    return frame


def splitTransactionTypes(frame: pd.DataFrame, log: CleaningLog) -> tuple[pd.DataFrame, pd.DataFrame]:
    # Separate cancellations (returns) and bad-debt adjustments from sales.
    isCancellation = frame["invoice"].str.startswith("C")
    isAdjustment = frame["invoice"].str.startswith("A")
    returns = frame.loc[isCancellation].copy()
    log.record("cancellations", "Moved cancellation invoices (prefix C) to a separate returns table.", int(isCancellation.sum()), int((~isCancellation).sum()),
               (returns["quantity"] * returns["price"]).sum())
    sales = frame.loc[~isCancellation & ~isAdjustment].copy()
    log.record("bad_debt_adjustments", "Removed accounting adjustments (prefix A, 'Adjust bad debt').", int(isAdjustment.sum()), len(sales))
    return sales, returns


def removeNonProducts(frame: pd.DataFrame, log: CleaningLog, nonProductCodes: set[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    isNonProduct = frame["stockCode"].isin({code.upper() for code in nonProductCodes})
    removed = frame.loc[isNonProduct]
    log.record("non_products", "Removed postage, fees, manual entries, samples, and test codes (kept in a fees table).", int(isNonProduct.sum()),
               int((~isNonProduct).sum()), (removed["quantity"] * removed["price"]).sum())
    return frame.loc[~isNonProduct].copy(), removed.copy()


def removeInvalidValues(frame: pd.DataFrame, log: CleaningLog) -> pd.DataFrame:
    invalidPrice = frame["price"] <= 0
    frame = frame.loc[~invalidPrice]
    log.record("invalid_price", "Removed lines with zero or negative unit price (free items, write-offs).", int(invalidPrice.sum()), len(frame))
    invalidQuantity = frame["quantity"] <= 0
    frame = frame.loc[~invalidQuantity]
    log.record("negative_quantity_non_cancellation", "Removed non-cancellation lines with quantity <= 0 (stock adjustments; none carry a customer).",
               int(invalidQuantity.sum()), len(frame))
    return frame


def fillDescriptions(frame: pd.DataFrame, log: CleaningLog) -> pd.DataFrame:
    # Use one canonical description per stock code (its most frequent spelling).
    canonical = (frame.dropna(subset=["description"]).groupby(["stockCode", "description"]).size()
                 .reset_index(name="lines").sort_values(["stockCode", "lines"], ascending=[True, False])
                 .drop_duplicates("stockCode").set_index("stockCode")["description"])
    missing = frame["description"].isna()
    changed = frame["description"].ne(frame["stockCode"].map(canonical)) & ~missing
    frame = frame.copy()
    frame["rawDescription"] = frame["description"]
    frame["description"] = frame["stockCode"].map(canonical)
    log.record("canonical_description", "Replaced missing or variant descriptions with the stock code's most frequent description.",
               int(missing.sum() + changed.sum()), len(frame))
    stillMissing = frame["description"].isna()
    frame = frame.loc[~stillMissing]
    log.record("missing_description", "Removed lines whose stock code never has a description.", int(stillMissing.sum()), len(frame))
    return frame


def matchReversals(sales: pd.DataFrame, returns: pd.DataFrame, windowDays: int) -> tuple[pd.Index, pd.Index]:
    # Sales lines exactly reversed by a later cancellation (same customer, item, and quantity) within the window. Matching is one-to-one: each cancellation reverses at most one purchase, the most recent eligible one.
    left = sales.loc[sales["customerId"].notna(), ["customerId", "stockCode", "quantity", "invoiceDate"]].reset_index(names="saleIndex")
    right = returns.loc[returns["customerId"].notna(), ["customerId", "stockCode", "quantity", "invoiceDate"]].reset_index(names="returnIndex")
    right["quantity"] = -right["quantity"]
    pairs = left.merge(right, on=["customerId", "stockCode", "quantity"], suffixes=("Sale", "Return"))
    lag = pairs["invoiceDateReturn"] - pairs["invoiceDateSale"]
    pairs = pairs.loc[(lag >= pd.Timedelta(0)) & (lag <= pd.Timedelta(days=windowDays))]
    pairs = pairs.sort_values(["returnIndex", "invoiceDateSale"], ascending=[True, False])
    matchedSales, matchedReturns, usedSales = [], [], set()
    for returnIndex, group in pairs.groupby("returnIndex", sort=False):
        for saleIndex in group["saleIndex"]:
            if saleIndex not in usedSales:
                usedSales.add(saleIndex)
                matchedSales.append(saleIndex)
                matchedReturns.append(returnIndex)
                break
    return pd.Index(matchedSales), pd.Index(matchedReturns)


def harmonizeInvoices(frame: pd.DataFrame, log: CleaningLog) -> pd.DataFrame:
    # One timestamp, customer, and country per invoice (a few invoices span two minutes or two labels).
    perInvoice = frame.groupby("invoice").agg(dates=("invoiceDate", "nunique"), countries=("country", "nunique"))
    inconsistent = perInvoice.index[(perInvoice["dates"] > 1) | (perInvoice["countries"] > 1)]
    frame = frame.copy()
    frame["invoiceDate"] = frame.groupby("invoice")["invoiceDate"].transform("min")
    frame["country"] = frame.groupby("invoice")["country"].transform(lambda values: values.mode().iloc[0])
    log.record("invoice_consistency", "Set each invoice's timestamp to its first line and its country to the most common label.",
               int(frame["invoice"].isin(inconsistent).sum()), len(frame))
    return frame


def enrichLines(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.copy()
    frame["revenue"] = frame["quantity"] * frame["price"]
    frame["hasCustomer"] = frame["customerId"].notna()
    codes = normalizeCountries(frame["country"])
    frame["iso2"] = codes["iso2"].to_numpy()
    frame["iso3"] = codes["iso3"].to_numpy()
    frame["countryName"] = codes["countryName"].to_numpy()
    frame["category"] = categorizeProducts(frame["description"]).to_numpy()
    frame["invoiceDay"] = frame["invoiceDate"].dt.normalize()
    frame["invoiceMonth"] = frame["invoiceDate"].dt.to_period("M").dt.to_timestamp()
    return frame


def buildOrders(sales: pd.DataFrame) -> pd.DataFrame:
    # Invoice-level orders for identified customers.
    known = sales.loc[sales["hasCustomer"]]
    orders = known.groupby("invoice").agg(
        customerId=("customerId", "first"),
        invoiceDate=("invoiceDate", "first"),
        country=("country", "first"),
        iso3=("iso3", "first"),
        revenue=("revenue", "sum"),
        lines=("stockCode", "size"),
        distinctProducts=("stockCode", "nunique"),
        units=("quantity", "sum"),
    ).reset_index()
    return orders.sort_values(["customerId", "invoiceDate"]).reset_index(drop=True)


def clean(raw: pd.DataFrame | None = None) -> dict[str, pd.DataFrame]:
    settings = loadConfig("models")["cleaning"]
    raw = loadRaw() if raw is None else raw
    log = CleaningLog(len(raw))
    log.record("raw", "Rows read from both workbook sheets.", 0, len(raw))
    frame = standardizeText(raw)
    frame = convertToUsd(frame)
    log.record("currency_conversion", "Restated every unit price from GBP to USD at the invoice-day FRED rate (original kept as priceGbp).", len(frame), len(frame))
    frame = removeDuplicates(frame, log)
    sales, returns = splitTransactionTypes(frame, log)
    sales, fees = removeNonProducts(sales, log, set(settings["nonProductStockCodes"]))
    returns = returns.loc[~returns["stockCode"].isin({code.upper() for code in settings["nonProductStockCodes"]})]
    sales = removeInvalidValues(sales, log)
    sales = fillDescriptions(sales, log)

    reversed_, reversingReturns = matchReversals(sales, returns, settings["reversalWindowDays"])
    reversedRevenue = (sales.loc[reversed_, "quantity"] * sales.loc[reversed_, "price"]).sum()
    sales = sales.drop(index=reversed_)
    # The cancellation side of each pair is dropped too, so returns and sales stay on the same basis
    returns = returns.drop(index=reversingReturns)
    log.record("reversed_orders", f"Removed purchases fully reversed by a matching cancellation within {settings['reversalWindowDays']} days, and those cancellations "
               "(net revenue zero; includes the 80,995- and 74,215-unit order errors).", len(reversed_), len(sales), reversedRevenue)

    sales = harmonizeInvoices(sales, log)
    sales = enrichLines(sales)
    returns = returns.loc[returns["price"] > 0].copy()
    returns["returnValue"] = -(returns["quantity"] * returns["price"])
    returns["iso3"] = normalizeCountries(returns["country"])["iso3"].to_numpy()
    sales["isQuantityOutlier"] = sales["quantity"] > settings["outlierQuantityFlag"]
    log.record("missing_customer_flag", "Kept lines without a customer ID for revenue, product, and country totals; excluded them from customer models.",
               int((~sales["hasCustomer"]).sum()), len(sales))

    orders = buildOrders(sales)
    return {"sales": sales.reset_index(drop=True), "returns": returns.reset_index(drop=True), "fees": fees.reset_index(drop=True),
            "orders": orders, "log": log.toFrame(), "reversedSaleCount": len(reversed_)}


def run() -> dict[str, pd.DataFrame]:
    result = clean()
    saveFrame(result["sales"], "processed", "salesLines")
    saveFrame(result["returns"], "processed", "returnLines")
    saveFrame(result["fees"], "processed", "feeLines")
    saveFrame(result["orders"], "processed", "customerOrders")
    saveTable(result["log"], "cleaning_log")
    sales = result["sales"]
    summary = {
        "salesLines": len(sales),
        "returnLines": len(result["returns"]),
        "orders": int(result["orders"]["invoice"].nunique()),
        "invoicesAll": int(sales["invoice"].nunique()),
        "customers": int(sales["customerId"].nunique()),
        "products": int(sales["stockCode"].nunique()),
        "countries": int(sales["iso3"].nunique()),
        "dateMin": sales["invoiceDate"].min(),
        "dateMax": sales["invoiceDate"].max(),
        "netSalesRevenue": round(float(sales["revenue"].sum()), 2),
        "identifiedCustomerRevenueShare": round(float(sales.loc[sales["hasCustomer"], "revenue"].sum() / sales["revenue"].sum()), 4),
        "returnValue": round(float(result["returns"]["returnValue"].sum()), 2),
        "quantityOutlierLines": int(sales["isQuantityOutlier"].sum()),
        "categoryShares": sales.groupby("category")["revenue"].sum().div(sales["revenue"].sum()).round(4).to_dict(),
    }
    saveJson(summary, "metrics", "cleaningSummary")
    print(result["log"].to_string())
    return result


if __name__ == "__main__":
    # Run through the canonical module path so pickled objects reference it, not __main__
    import importlib

    importlib.import_module("opportunityEngine.data.cleaning").run()

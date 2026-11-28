# Automated checks on the processed datasets. The pipeline stops if any check fails.

from __future__ import annotations

import pandas as pd

from opportunityEngine.config import loadConfig, loadFrame, saveJson


def validateSales(sales: pd.DataFrame) -> list[dict]:
    nonProducts = {code.upper() for code in loadConfig("models")["cleaning"]["nonProductStockCodes"]}
    checks = [
        ("no_cancellations_in_sales", not sales["invoice"].str.startswith(("C", "A")).any()),
        ("positive_quantity", bool((sales["quantity"] > 0).all())),
        ("positive_price", bool((sales["price"] > 0).all())),
        ("revenue_matches_quantity_times_price", bool(((sales["quantity"] * sales["price"]) - sales["revenue"]).abs().max() < 1e-9)),
        ("no_non_product_codes", not sales["stockCode"].isin(nonProducts).any()),
        ("no_missing_description", bool(sales["description"].notna().all())),
        ("each_source_row_once", not sales.duplicated(["sourceSheet", "sourceRow"]).any()),
        # Invoice timestamp harmonization can make two scans of one item look identical; a handful is expected
        ("near_zero_repeated_lines", int(sales.duplicated(["invoice", "stockCode", "quantity", "price", "invoiceDate", "customerId"]).sum()) <= 10),
        ("dates_within_study_period", bool(sales["invoiceDate"].between("2009-12-01", "2011-12-10").all())),
        ("one_date_per_invoice", bool(sales.groupby("invoice")["invoiceDate"].nunique().max() == 1)),
        ("one_country_per_invoice", bool(sales.groupby("invoice")["country"].nunique().max() == 1)),
        ("iso3_present_for_named_countries", bool(sales.loc[~sales["country"].isin(["Unspecified", "European Community", "West Indies"]), "iso3"].notna().all())),
        ("one_description_per_stock_code", bool(sales.groupby("stockCode")["description"].nunique().max() == 1)),
        ("categories_assigned", bool(sales["category"].notna().all())),
    ]
    return [{"dataset": "salesLines", "check": name, "passed": bool(passed)} for name, passed in checks]


def validateOrders(orders: pd.DataFrame, sales: pd.DataFrame) -> list[dict]:
    known = sales.loc[sales["hasCustomer"]]
    checks = [
        ("unique_invoice", bool(orders["invoice"].is_unique)),
        ("all_orders_have_customer", bool(orders["customerId"].notna().all())),
        ("order_revenue_reconciles_with_lines", abs(orders["revenue"].sum() - known["revenue"].sum()) < 1e-3),
        ("positive_order_revenue", bool((orders["revenue"] > 0).all())),
    ]
    return [{"dataset": "customerOrders", "check": name, "passed": bool(passed)} for name, passed in checks]


def validateReturns(returns: pd.DataFrame) -> list[dict]:
    checks = [
        ("only_cancellations", bool(returns["invoice"].str.startswith("C").all())),
        ("negative_quantity", bool((returns["quantity"] < 0).all())),
        ("positive_return_value", bool((returns["returnValue"] > 0).all())),
    ]
    return [{"dataset": "returnLines", "check": name, "passed": bool(passed)} for name, passed in checks]


def run() -> list[dict]:
    sales = loadFrame("processed", "salesLines")
    results = validateSales(sales) + validateOrders(loadFrame("processed", "customerOrders"), sales) + validateReturns(loadFrame("processed", "returnLines"))
    saveJson(results, "metrics", "dataValidation")
    failed = [result for result in results if not result["passed"]]
    if failed:
        raise AssertionError(f"Data validation failed: {failed}")
    print(f"All {len(results)} data validation checks passed")
    return results


if __name__ == "__main__":
    # Run through the canonical module path so pickled objects reference it, not __main__
    import importlib

    importlib.import_module("opportunityEngine.data.validation").run()

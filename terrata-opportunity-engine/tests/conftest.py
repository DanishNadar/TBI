# Shared fixtures: small synthetic transaction tables with known answers.

from __future__ import annotations

import pandas as pd
import pytest

from opportunityEngine.config import PATHS


def line(invoice, stockCode, quantity, date, price, customerId, country="United Kingdom", description=None, sheet="Year 2010-2011", row=0):
    return {"invoice": invoice, "stockCode": stockCode, "description": description or f"ITEM {stockCode}", "quantity": quantity,
            "invoiceDate": pd.Timestamp(date), "price": price, "customerId": customerId, "country": country, "sourceSheet": sheet, "sourceRow": row}


@pytest.fixture
def rawLines() -> pd.DataFrame:
    rows = [
        line("100", "10001", 2, "2010-01-05 10:00", 3.0, 1.0, row=1),
        line("100", "10002", 1, "2010-01-05 10:00", 5.0, 1.0, row=2),
        line("100", "10002", 1, "2010-01-05 10:00", 5.0, 1.0, row=3),          # exact duplicate
        line("101", "POST", 1, "2010-01-06 11:00", 18.0, 1.0, row=4),          # non-product
        line("102", "10001", 10, "2010-02-01 09:00", 3.0, 2.0, country="EIRE", row=5),
        line("C103", "10001", -10, "2010-02-03 09:00", 3.0, 2.0, country="EIRE", row=6),  # reverses invoice 102
        line("104", "10003", 4, "2010-03-01 12:00", 0.0, 3.0, row=7),          # zero price
        line("105", "10003", -5, "2010-03-02 12:00", 1.0, None, row=8),       # stock adjustment
        line("A106", "B", 1, "2010-03-03 12:00", -100.0, None, row=9),        # bad debt
        line("107", "10004", 3, "2010-04-01 08:00", 2.0, None, description=None, row=10),
    ]
    frame = pd.DataFrame(rows)
    frame.loc[frame["invoice"] == "107", "description"] = None
    frame["customerId"] = frame["customerId"].astype("float64")
    return frame


@pytest.fixture
def orders() -> pd.DataFrame:
    # Customer 1 orders monthly; customer 2 once; customer 3 only after the test cutoff.
    rows = []
    for index, month in enumerate(["2010-01-10", "2010-02-10", "2010-03-10", "2010-04-10"]):
        rows.append({"invoice": f"A{index}", "customerId": 1, "invoiceDate": pd.Timestamp(month), "country": "United Kingdom", "iso3": "GBR",
                     "revenue": 100.0 * (index + 1), "lines": 2, "distinctProducts": 2, "units": 10})
    rows.append({"invoice": "B0", "customerId": 2, "invoiceDate": pd.Timestamp("2010-02-20"), "country": "Germany", "iso3": "DEU", "revenue": 50.0,
                 "lines": 1, "distinctProducts": 1, "units": 5})
    rows.append({"invoice": "C0", "customerId": 3, "invoiceDate": pd.Timestamp("2010-05-01"), "country": "France", "iso3": "FRA", "revenue": 70.0,
                 "lines": 1, "distinctProducts": 1, "units": 7})
    return pd.DataFrame(rows)


@pytest.fixture
def orderLines(orders) -> pd.DataFrame:
    rows = []
    for order in orders.itertuples():
        rows.append({"invoice": order.invoice, "customerId": order.customerId, "invoiceDate": order.invoiceDate, "stockCode": "10001",
                     "category": "home_decor", "revenue": order.revenue / 2, "hasCustomer": True, "price": 1.0})
        rows.append({"invoice": order.invoice, "customerId": order.customerId, "invoiceDate": order.invoiceDate, "stockCode": "10002",
                     "category": "seasonal", "revenue": order.revenue / 2, "hasCustomer": True, "price": 1.0})
    return pd.DataFrame(rows)


@pytest.fixture
def emptyReturns() -> pd.DataFrame:
    return pd.DataFrame({"invoice": pd.Series(dtype=str), "customerId": pd.Series(dtype=float), "invoiceDate": pd.Series(dtype="datetime64[ns]"),
                         "returnValue": pd.Series(dtype=float)})


def requiresOutputs(*names: str):
    # Skip tests that need pipeline outputs when they have not been generated.
    missing = [name for name in names if not (PATHS["api"] / f"{name}.json").exists() and not (PATHS["metrics"] / f"{name}.json").exists()]
    return pytest.mark.skipif(bool(missing), reason=f"pipeline outputs missing: {missing}")

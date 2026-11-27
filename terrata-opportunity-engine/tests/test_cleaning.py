import pandas as pd
import pytest

from opportunityEngine.config import PATHS, loadFrame
from opportunityEngine.data import cleaning
from opportunityEngine.data.countries import normalizeCountries
from opportunityEngine.data.productCategories import categorizeDescription
from opportunityEngine.data.validation import validateOrders, validateSales


def prepared(rawLines):
    log = cleaning.CleaningLog(len(rawLines))
    frame = cleaning.standardizeText(rawLines)
    frame = frame.loc[~frame.duplicated(cleaning.KEY_COLUMNS)]
    return frame, log


def test_split_moves_cancellations_and_drops_adjustments(rawLines):
    frame, log = prepared(rawLines)
    sales, returns = cleaning.splitTransactionTypes(frame, log)
    assert set(returns["invoice"]) == {"C103"}
    assert not sales["invoice"].str.startswith(("C", "A")).any()


def test_non_products_and_invalid_values_removed(rawLines):
    frame, log = prepared(rawLines)
    sales, _ = cleaning.splitTransactionTypes(frame, log)
    sales, fees = cleaning.removeNonProducts(sales, log, {"POST"})
    assert set(fees["stockCode"]) == {"POST"}
    sales = cleaning.removeInvalidValues(sales, log)
    assert (sales["price"] > 0).all() and (sales["quantity"] > 0).all()
    assert "104" not in set(sales["invoice"]) and "105" not in set(sales["invoice"])


def test_reversal_matching_is_one_to_one(rawLines):
    frame, log = prepared(rawLines)
    sales, returns = cleaning.splitTransactionTypes(frame, log)
    matchedSales, matchedReturns = cleaning.matchReversals(sales, returns, windowDays=30)
    assert list(sales.loc[matchedSales, "invoice"]) == ["102"]
    assert list(returns.loc[matchedReturns, "invoice"]) == ["C103"]


def test_reversal_requires_window():
    sales = pd.DataFrame({"customerId": [1.0], "stockCode": ["X"], "quantity": [5], "invoiceDate": [pd.Timestamp("2010-01-01")]})
    returns = pd.DataFrame({"customerId": [1.0], "stockCode": ["X"], "quantity": [-5], "invoiceDate": [pd.Timestamp("2010-06-01")]})
    matched, _ = cleaning.matchReversals(sales, returns, windowDays=30)
    assert len(matched) == 0


def test_canonical_description_fills_missing():
    frame = pd.DataFrame({"stockCode": ["A", "A", "A", "B"], "description": ["RED BAG", "RED BAG", None, "MUG"]})
    log = cleaning.CleaningLog(4)
    filled = cleaning.fillDescriptions(frame, log)
    assert filled.loc[filled["stockCode"] == "A", "description"].eq("RED BAG").all()


def test_sheet_overlap_and_exact_duplicates_removed(rawLines):
    first = rawLines.assign(sourceSheet="Year 2009-2010")
    overlap = first.loc[first["invoiceDate"] <= "2010-01-31"].assign(sourceSheet="Year 2010-2011")
    later = rawLines.loc[rawLines["invoiceDate"] > "2010-01-31"].assign(sourceSheet="Year 2010-2011")
    stacked = cleaning.standardizeText(pd.concat([first.loc[first["invoiceDate"] <= "2010-01-31"], overlap, later], ignore_index=True))
    log = cleaning.CleaningLog(len(stacked))
    deduplicated = cleaning.removeDuplicates(stacked, log)
    steps = {step["step"]: step["rowsAffected"] for step in log.steps}
    assert steps["sheet_overlap"] == len(overlap)
    assert steps["exact_duplicates"] == 1
    assert not deduplicated.duplicated(cleaning.KEY_COLUMNS).any()


def test_country_normalization():
    codes = normalizeCountries(pd.Series(["EIRE", "RSA", "USA", "Channel Islands", "Unspecified"]))
    assert list(codes["iso3"][:4]) == ["IRL", "ZAF", "USA", "CHI"]
    assert pd.isna(codes["iso3"].iloc[4])
    with pytest.raises(ValueError):
        normalizeCountries(pd.Series(["Atlantis"]))


@pytest.mark.parametrize("description, expected", [
    ("WHITE HANGING HEART T-LIGHT HOLDER", "lighting_candles"),
    ("JUMBO BAG RED RETROSPOT", "bags"),
    ("PAPER CHAIN KIT 50'S CHRISTMAS", "seasonal"),
    ("SPRING TOP", "other"),  # "RING" must not match inside "SPRING"
    ("DIAMANTE NECKLACE", "jewellery"),
    ("HOT WATER BOTTLE KEEP CALM", "textiles"),
    (None, "other"),
])
def test_product_categories(description, expected):
    assert categorizeDescription(description) == expected


@pytest.mark.skipif(not (PATHS["processed"] / "salesLines.pkl").exists(), reason="processed data not generated")
def test_processed_data_passes_validation():
    sales = loadFrame("processed", "salesLines")
    results = validateSales(sales) + validateOrders(loadFrame("processed", "customerOrders"), sales)
    failed = [result["check"] for result in results if not result["passed"]]
    assert failed == []


def test_usd_conversion_uses_invoice_day_rate():
    from opportunityEngine.data.fxRates import convertToUsd, usdPerGbpDaily
    frame = pd.DataFrame({"invoiceDate": pd.to_datetime(["2010-03-05 10:00", "2010-03-06 11:00"]), "price": [2.0, 2.0]})
    converted = convertToUsd(frame)
    friday = usdPerGbpDaily().loc["2010-03-05"]
    assert converted["priceGbp"].tolist() == [2.0, 2.0]
    assert converted["price"].iloc[0] == pytest.approx(2.0 * friday)
    # Saturday has no published rate, so Friday's carries forward
    assert converted["price"].iloc[1] == pytest.approx(2.0 * friday)

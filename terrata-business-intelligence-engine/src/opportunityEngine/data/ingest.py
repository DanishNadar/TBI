# Read the Online Retail II workbook once and keep an untouched copy of every row.

from __future__ import annotations

import zipfile

import pandas as pd

from opportunityEngine.config import loadConfig, loadFrame, repoPath, saveFrame, saveJson

RAW_COLUMNS = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country"]
COLUMN_NAMES = {
    "Invoice": "invoice",
    "StockCode": "stockCode",
    "Description": "description",
    "Quantity": "quantity",
    "InvoiceDate": "invoiceDate",
    "Price": "price",
    "Customer ID": "customerId",
    "Country": "country",
}


def ensureWorkbook() -> None:
    # Extract the workbook from the course archive if it is not already in data/raw.
    settings = loadConfig("datasets")["onlineRetail"]
    workbook = repoPath(settings["workbookPath"])
    if workbook.exists():
        return
    workbook.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(settings["archivePath"]) as archive:
        archive.extract(workbook.name, workbook.parent)


def readWorkbook() -> tuple[pd.DataFrame, dict]:
    # All sheets stacked, with the source sheet and original row number kept for traceability.
    settings = loadConfig("datasets")["onlineRetail"]
    workbook = repoPath(settings["workbookPath"])
    sheets = pd.read_excel(workbook, sheet_name=None, dtype={"Invoice": str, "StockCode": str, "Description": str, "Country": str})
    schema = {"workbook": workbook.name, "sheets": {}}
    frames = []
    for sheetName, frame in sheets.items():
        schema["sheets"][sheetName] = {
            "rows": int(len(frame)),
            "columns": {column: str(dtype) for column, dtype in frame.dtypes.items()},
            "minDate": frame["InvoiceDate"].min().isoformat(),
            "maxDate": frame["InvoiceDate"].max().isoformat(),
        }
        missing = set(RAW_COLUMNS) - set(frame.columns)
        if missing:
            raise ValueError(f"Sheet {sheetName} lacks expected columns {missing}")
        frame = frame[RAW_COLUMNS].rename(columns=COLUMN_NAMES)
        frame["sourceSheet"] = sheetName
        frame["sourceRow"] = range(2, len(frame) + 2)  # Excel row number (row 1 is the header)
        frames.append(frame)
    raw = pd.concat(frames, ignore_index=True)
    return raw, schema


def run() -> pd.DataFrame:
    ensureWorkbook()
    raw, schema = readWorkbook()
    saveFrame(raw, "interim", "rawTransactions")
    saveJson(schema, "metrics", "rawSchema")
    print(f"Ingested {len(raw):,} rows from {len(schema['sheets'])} sheets")
    return raw


def loadRaw() -> pd.DataFrame:
    return loadFrame("interim", "rawTransactions")


if __name__ == "__main__":
    # Run through the canonical module path so pickled objects reference it, not __main__
    import importlib

    importlib.import_module("opportunityEngine.data.ingest").run()

"""Import vendor quotes from a CSV file.

Columns: vendor (required), setup_fee, monthly_fee, timeline_weeks,
contract_months, support. Blank cells mean "not stated" (None). Bad rows are
reported with their row number and reason; good rows still load.
Row 1 is the header, so the first quote is row 2.
"""
import csv
import io
import re

from extract import NUMBER_FIELDS, WHOLE_FIELDS

_NUMBER = re.compile(r"\d+(?:\.\d+)?")
_NEGATIVE = re.compile(r"-\d+(?:\.\d+)?")


def parse_number(raw, field):
    """Return a number or None for blank. Raise ValueError with a readable reason."""
    cleaned = (raw or "").strip().replace("$", "").replace(",", "").strip()
    if cleaned == "":
        return None
    if _NEGATIVE.fullmatch(cleaned):
        raise ValueError(f'{field} must not be negative (got "{raw.strip()}")')
    if not _NUMBER.fullmatch(cleaned):
        raise ValueError(f'{field} must be a number (got "{raw.strip()}")')
    if field in WHOLE_FIELDS:
        if "." in cleaned:
            raise ValueError(f'{field} must be a whole number (got "{raw.strip()}")')
        return int(cleaned)
    return float(cleaned)


def rows_from_csv(text):
    """Return (rows, errors). errors is a list of readable strings."""
    text = text.lstrip("﻿")
    if not text.strip():
        return [], ["file is empty"]
    records = list(csv.reader(io.StringIO(text, newline="")))
    header = [h.strip().lower() for h in records[0]]
    if "vendor" not in header:
        return [], ['missing required column "vendor"']
    rows, errors = [], []
    for number, record in enumerate(records[1:], start=2):
        if not any(cell.strip() for cell in record):
            continue
        cells = {h: (record[i] if i < len(record) else "") for i, h in enumerate(header)}
        vendor = cells.get("vendor", "").strip()
        if not vendor:
            errors.append(f"row {number}: vendor is required")
            continue
        row = {"vendor": vendor, "support": cells.get("support", "").strip()}
        bad = False
        for field in NUMBER_FIELDS:
            try:
                row[field] = parse_number(cells.get(field, ""), field)
            except ValueError as e:
                errors.append(f"row {number}: {e}")
                bad = True
        if not bad:
            rows.append(row)
    return rows, errors


def load_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return rows_from_csv(f.read())

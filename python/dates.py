"""Date parsing for mixed Excel serials, ISO strings, and day-first text.

Slash dates such as 03/04/2025 are treated as day-first (3 April 2025). That
rule is documented in the README because the same string is ambiguous without
a locale policy.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

import pandas as pd

from python.mappings import collapse_whitespace

# Excel's Windows serial origin. Serial 1 is 1899-12-31, with the 1900 leap-year
# bug, so the practical origin used by pandas and Power Query is 1899-12-30.
EXCEL_ORIGIN = datetime(1899, 12, 30)

DAY_FIRST_FORMATS = (
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%d.%m.%Y",
    "%d/%m/%y",
    "%d-%m-%y",
    "%d %b %Y",
    "%d %B %Y",
    "%d-%b-%Y",
    "%d-%b-%y",
    "%b %d, %Y",
    "%B %d, %Y",
    "%b %d %Y",
)


def parse_excel_serial(value: float) -> date | None:
    """Convert an Excel serial number to a date, or None if out of range."""
    if value < 20000 or value > 80000:
        return None
    parsed = EXCEL_ORIGIN + timedelta(days=float(value))
    return parsed.date()


def parse_date(value: Any) -> date | None:
    """Parse one messy date cell. Returns None when the value cannot be read."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, pd.Timestamp):
        if pd.isna(value):
            return None
        return value.date()
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return parse_excel_serial(float(value))

    text = collapse_whitespace(value)
    if not text:
        return None

    # Numeric strings are treated as Excel serials when they fall in range.
    try:
        numeric = float(text)
    except ValueError:
        numeric = None
    if numeric is not None and text.replace(".", "", 1).isdigit():
        serial = parse_excel_serial(numeric)
        if serial is not None:
            return serial

    for fmt in DAY_FIRST_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue

    # Last resort: pandas with day-first enabled, still rejecting nonsense.
    parsed = pd.to_datetime(text, dayfirst=True, errors="coerce")
    if pd.isna(parsed):
        return None
    return parsed.date()

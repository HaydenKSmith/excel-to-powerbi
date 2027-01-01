"""Turn the messy monthly Excel tracker into a star-schema set of tables.

The steps match the Power Query scripts in ``powerquery/``:

1. Read every sheet and keep those that contain a job-id header.
2. Find the header row beneath any title banners.
3. Rename columns through the alias map.
4. Drop blank rows, totals rows, and rows without a job id.
5. Standardise text, dates, categories, and SLA hours.
6. Deduplicate on job id, keeping the last occurrence.
7. Build dimension tables and replace labels with surrogate keys.
"""

from __future__ import annotations

from calendar import monthrange
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from python.dates import parse_date
from python.mappings import (
    CANCELLED_STATUSES,
    CATEGORY_ALIASES,
    CATEGORY_SORT,
    CLOSED_STATUSES,
    COLUMN_ALIASES,
    OPEN_STATUSES,
    PRIORITY_ALIASES,
    PRIORITY_SORT,
    REGION_ALIASES,
    REGION_SORT,
    SLA_HOURS_BY_PRIORITY,
    STATUS_ALIASES,
    STATUS_SORT,
    collapse_whitespace,
    header_to_field,
    is_blank_row,
    is_totals_label,
    lookup,
    standardise_job_id,
    standardise_person_name,
)

CANONICAL_COLUMNS = list(COLUMN_ALIASES.keys())
HEADER_SCAN_ROWS = 12


def find_header_row(frame: pd.DataFrame) -> int | None:
    """Return the first row that looks like a job table header."""
    limit = min(HEADER_SCAN_ROWS, len(frame))
    for index in range(limit):
        fields = {header_to_field(value) for value in frame.iloc[index].tolist()}
        if "job_id" in fields and "opened" in fields:
            return index
    return None


def read_job_sheet(path: Path, sheet_name: str) -> pd.DataFrame | None:
    """Read one worksheet and return canonical columns, or None if it is not jobs."""
    raw = pd.read_excel(path, sheet_name=sheet_name, header=None, dtype=object)
    if raw.empty:
        return None

    header_row = find_header_row(raw)
    if header_row is None:
        return None

    headers = raw.iloc[header_row].tolist()
    body = raw.iloc[header_row + 1 :].copy()
    body.columns = range(len(headers))

    rename: dict[int, str] = {}
    used_fields: set[str] = set()
    for position, header in enumerate(headers):
        field = header_to_field(header)
        if field and field not in used_fields:
            rename[position] = field
            used_fields.add(field)

    body = body.rename(columns=rename)
    for field in CANONICAL_COLUMNS:
        if field not in body.columns:
            body[field] = pd.NA

    body = body[CANONICAL_COLUMNS].copy()
    body["source_sheet"] = sheet_name
    return body.reset_index(drop=True)


def drop_noise_rows(frame: pd.DataFrame) -> pd.DataFrame:
    """Remove blank rows, totals footers, and rows with no job id."""
    keep_mask = []
    for record in frame.itertuples(index=False):
        values = list(record)[:-1]  # exclude source_sheet
        if is_blank_row(values):
            keep_mask.append(False)
            continue
        if is_totals_label(record.job_id) or is_totals_label(record.region):
            keep_mask.append(False)
            continue
        if not standardise_job_id(record.job_id):
            keep_mask.append(False)
            continue
        keep_mask.append(True)
    return frame.loc[keep_mask].reset_index(drop=True)


def parse_sla_hours(value: Any, priority: str) -> int:
    """Use the sheet value when it is a positive number, otherwise the priority default."""
    text = collapse_whitespace(value)
    if text:
        try:
            hours = float(text)
            if hours > 0:
                return int(round(hours))
        except ValueError:
            pass
    return SLA_HOURS_BY_PRIORITY.get(priority, 72)


def standardise_jobs(frame: pd.DataFrame) -> pd.DataFrame:
    """Apply label maps, date parsing, and derived SLA fields."""
    cleaned = frame.copy()
    cleaned["job_id"] = cleaned["job_id"].map(standardise_job_id)
    cleaned["region"] = cleaned["region"].map(lambda value: lookup(REGION_ALIASES, value))
    cleaned["category"] = cleaned["category"].map(lambda value: lookup(CATEGORY_ALIASES, value))
    cleaned["priority"] = cleaned["priority"].map(lambda value: lookup(PRIORITY_ALIASES, value))
    cleaned["status"] = cleaned["status"].map(lambda value: lookup(STATUS_ALIASES, value))
    cleaned["technician"] = cleaned["technician"].map(standardise_person_name)
    cleaned["notes"] = cleaned["notes"].map(collapse_whitespace)
    cleaned["opened_date"] = cleaned["opened"].map(parse_date)
    cleaned["closed_date"] = cleaned["closed"].map(parse_date)

    # Drop rows whose opened date cannot be read; they cannot join to DimDate.
    cleaned = cleaned[cleaned["opened_date"].notna()].copy()

    cleaned["sla_hours"] = [
        parse_sla_hours(sla, priority)
        for sla, priority in zip(cleaned["sla_hours"], cleaned["priority"], strict=True)
    ]

    turnaround = []
    sla_met = []
    for opened, closed, hours, status in zip(
        cleaned["opened_date"],
        cleaned["closed_date"],
        cleaned["sla_hours"],
        cleaned["status"],
        strict=True,
    ):
        if closed is None or status not in CLOSED_STATUSES:
            turnaround.append(pd.NA)
            sla_met.append(pd.NA)
            continue
        # The tracker stores dates, not timestamps. Same-day close is treated
        # as 4 hours; each extra calendar day adds 24 hours.
        if closed < opened:
            turnaround.append(pd.NA)
            sla_met.append(pd.NA)
            continue
        delta_hours = 4.0 if closed == opened else float((closed - opened).days * 24)
        turnaround.append(delta_hours)
        sla_met.append(delta_hours <= hours)

    cleaned["turnaround_hours"] = turnaround
    cleaned["sla_met"] = sla_met
    cleaned["is_open"] = cleaned["status"].isin(OPEN_STATUSES)
    cleaned["is_closed"] = cleaned["status"].isin(CLOSED_STATUSES)
    cleaned["is_cancelled"] = cleaned["status"].isin(CANCELLED_STATUSES)
    return cleaned.reset_index(drop=True)


def deduplicate_jobs(frame: pd.DataFrame) -> pd.DataFrame:
    """Keep the last row for each job id so later monthly corrections win."""
    return frame.drop_duplicates(subset=["job_id"], keep="last").reset_index(drop=True)


def as_of_date(frame: pd.DataFrame) -> date:
    """Snapshot date for backlog age: the latest opened or closed date in the file."""
    candidates = [value for value in list(frame["opened_date"]) + list(frame["closed_date"]) if value]
    return max(candidates)


def add_age_days(frame: pd.DataFrame, snapshot: date) -> pd.DataFrame:
    """Age open jobs from opened date to the snapshot; closed jobs have no backlog age."""
    result = frame.copy()
    ages = []
    for opened, is_open in zip(result["opened_date"], result["is_open"], strict=True):
        if is_open and opened is not None:
            ages.append((snapshot - opened).days)
        else:
            ages.append(pd.NA)
    result["age_days"] = ages
    return result


def build_dimension(values: pd.Series, key_name: str, label_name: str, sort_map: dict[str, int] | None = None) -> pd.DataFrame:
    """Build a compact dimension with a surrogate key starting at 1."""
    labels = sorted({collapse_whitespace(value) or "Unknown" for value in values.tolist()})
    if sort_map is not None:
        labels = sorted(labels, key=lambda label: (sort_map.get(label, 99), label))
    rows = []
    for index, label in enumerate(labels, start=1):
        row = {key_name: index, label_name: label}
        if sort_map is not None:
            row["sort_order"] = sort_map.get(label, 99)
        rows.append(row)
    return pd.DataFrame(rows)


def build_date_dimension(frame: pd.DataFrame) -> pd.DataFrame:
    """Create a daily date table covering every opened and closed date."""
    dates = [value for value in list(frame["opened_date"]) + list(frame["closed_date"]) if value]
    start = min(dates).replace(day=1)
    last = max(dates)
    end = date(last.year, last.month, monthrange(last.year, last.month)[1])

    days = pd.date_range(start, end, freq="D")
    dim = pd.DataFrame({"date": days.date})
    dim["date_key"] = dim["date"].map(lambda value: int(value.strftime("%Y%m%d")))
    dim["year"] = dim["date"].map(lambda value: value.year)
    dim["quarter_number"] = dim["date"].map(lambda value: (value.month - 1) // 3 + 1)
    dim["quarter"] = dim["quarter_number"].map(lambda value: f"Q{value}")
    dim["month_number"] = dim["date"].map(lambda value: value.month)
    dim["month_name"] = dim["date"].map(lambda value: value.strftime("%b"))
    dim["month_year"] = dim["date"].map(lambda value: value.strftime("%b %Y"))
    dim["month_year_sort"] = dim["year"] * 100 + dim["month_number"]
    dim["day_of_week_number"] = dim["date"].map(lambda value: value.isoweekday())
    dim["day_of_week"] = dim["date"].map(lambda value: value.strftime("%a"))
    return dim[
        [
            "date_key",
            "date",
            "year",
            "quarter_number",
            "quarter",
            "month_number",
            "month_name",
            "month_year",
            "month_year_sort",
            "day_of_week_number",
            "day_of_week",
        ]
    ]


def attach_keys(jobs: pd.DataFrame, dimensions: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Replace dimension labels on the fact table with surrogate keys."""
    fact = jobs.copy()
    fact = fact.merge(dimensions["region"][["region_key", "region"]], on="region", how="left")
    fact = fact.merge(dimensions["category"][["category_key", "category"]], on="category", how="left")
    fact = fact.merge(dimensions["priority"][["priority_key", "priority"]], on="priority", how="left")
    fact = fact.merge(dimensions["status"][["status_key", "status"]], on="status", how="left")
    fact = fact.merge(dimensions["technician"][["technician_key", "technician"]], on="technician", how="left")
    fact["opened_date_key"] = fact["opened_date"].map(lambda value: int(value.strftime("%Y%m%d")))
    fact["closed_date_key"] = fact["closed_date"].map(
        lambda value: int(value.strftime("%Y%m%d")) if value else pd.NA
    )
    fact.insert(0, "job_key", range(1, len(fact) + 1))
    return fact[
        [
            "job_key",
            "job_id",
            "opened_date",
            "closed_date",
            "opened_date_key",
            "closed_date_key",
            "region_key",
            "category_key",
            "priority_key",
            "status_key",
            "technician_key",
            "sla_hours",
            "turnaround_hours",
            "sla_met",
            "is_open",
            "is_closed",
            "is_cancelled",
            "age_days",
            "source_sheet",
            "notes",
        ]
    ]


def combine_workbook(path: Path) -> pd.DataFrame:
    """Read and combine every job sheet in the workbook."""
    workbook = pd.ExcelFile(path)
    frames = []
    for sheet_name in workbook.sheet_names:
        sheet = read_job_sheet(path, sheet_name)
        if sheet is None:
            continue
        frames.append(drop_noise_rows(sheet))
    if not frames:
        raise ValueError(f"No job sheets found in {path}")
    combined = pd.concat(frames, ignore_index=True)
    return combined


def build_model(path: Path) -> dict[str, pd.DataFrame]:
    """Run the full clean-and-model pipeline and return named tables."""
    combined = combine_workbook(path)
    standardised = standardise_jobs(combined)
    unique_jobs = deduplicate_jobs(standardised)
    snapshot = as_of_date(unique_jobs)
    aged = add_age_days(unique_jobs, snapshot)

    dimensions = {
        "region": build_dimension(aged["region"], "region_key", "region", REGION_SORT),
        "category": build_dimension(aged["category"], "category_key", "category", CATEGORY_SORT),
        "priority": build_dimension(aged["priority"], "priority_key", "priority", PRIORITY_SORT),
        "status": build_dimension(aged["status"], "status_key", "status", STATUS_SORT),
        "technician": build_dimension(aged["technician"], "technician_key", "technician"),
        "date": build_date_dimension(aged),
    }
    fact = attach_keys(aged, dimensions)
    return {
        "FactJob": fact,
        "DimRegion": dimensions["region"],
        "DimCategory": dimensions["category"],
        "DimPriority": dimensions["priority"],
        "DimStatus": dimensions["status"],
        "DimTechnician": dimensions["technician"],
        "DimDate": dimensions["date"],
        "_snapshot": pd.DataFrame({"as_of_date": [snapshot]}),
    }


def write_outputs(tables: dict[str, pd.DataFrame], output_dir: Path) -> None:
    """Write fact and dimension tables to CSV and a single Excel workbook."""
    output_dir.mkdir(parents=True, exist_ok=True)
    excel_path = output_dir / "field_service_model.xlsx"
    with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
        for name, table in tables.items():
            if name.startswith("_"):
                continue
            csv_path = output_dir / f"{name}.csv"
            table.to_csv(csv_path, index=False)
            table.to_excel(writer, sheet_name=name, index=False)

"""Generate the messy field-service job tracker used by this project.

The workbook is intentionally awkward: monthly tabs, title banners, merged
headers, mixed date formats, free-text labels, blank rows, totals footers,
and duplicate job ids. Re-running this script overwrites
``sample_data/field_service_jobs.xlsx``.
"""

from __future__ import annotations

import argparse
import random
from datetime import date, datetime, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "sample_data" / "field_service_jobs.xlsx"

REGIONS = ["North", "South", "East", "West", "Central"]
CATEGORIES = ["Repair", "Installation", "Inspection", "Maintenance", "Call-out"]
PRIORITIES = ["Critical", "High", "Medium", "Low"]
TECHNICIANS = [
    "Alex Morgan",
    "Sam Patel",
    "Jordan Lee",
    "Riley Chen",
    "Casey Brooks",
    "Morgan Diaz",
    "Jamie Okonkwo",
    "Taylor Singh",
]

# Each month uses a slightly different sheet name and header set, which is
# typical of a tracker that grew by copying last month's tab.
MONTHS = [
    {
        "year": 2025,
        "month": 1,
        "sheet": "Jan 2025",
        "headers": [
            "Job ID",
            "Opened",
            "Closed",
            "Region",
            "Category",
            "Priority",
            "Status",
            "Technician",
            "SLA Hours",
            "Notes",
        ],
        "title_rows": 2,
    },
    {
        "year": 2025,
        "month": 2,
        "sheet": "Feb-2025",
        "headers": [
            "JobID",
            "Date Opened",
            "Date Closed",
            "Region",
            "Job Type",
            "Priority",
            "Status",
            "Assigned To",
            "SLA",
            "Comments",
        ],
        "title_rows": 3,
    },
    {
        "year": 2025,
        "month": 3,
        "sheet": "March",
        "headers": [
            "Ticket ID",
            "Open Date",
            "Close Date",
            "Area",
            "Work Type",
            "Severity",
            "Job Status",
            "Engineer",
            "SLA Hrs",
            "Remarks",
        ],
        "title_rows": 2,
    },
    {
        "year": 2025,
        "month": 4,
        "sheet": "April_2025",
        "headers": [
            "Job ID ",
            "Opened Date",
            "Closed Date",
            "Region",
            "Category",
            "Prio",
            "Status",
            "Technician",
            "Target Hours",
            "Notes",
        ],
        "title_rows": 2,
    },
    {
        "year": 2025,
        "month": 5,
        "sheet": "May",
        "headers": [
            "Job ID",
            "Opened",
            "Closed",
            "Territory",
            "Type",
            "Priority",
            "State",
            "Tech",
            "SLA Hours",
            "Notes",
        ],
        "title_rows": 3,
    },
    {
        "year": 2025,
        "month": 6,
        "sheet": "June 2025",
        "headers": [
            "Job ID",
            "Opened",
            "Closed",
            "Region",
            "Category",
            "Priority",
            "Status",
            "Technician",
            "SLA Hours",
            "Notes",
        ],
        "title_rows": 2,
    },
]

REGION_VARIANTS = {
    "North": ["North", "north", "NORTH", "N", "N.", "North Region", "Nrth"],
    "South": ["South", "south", "SOUTH", "S"],
    "East": ["East", "east", "EAST", "E"],
    "West": ["West", "west", "WEST", "W"],
    "Central": ["Central", "central", "CENTRAL", "Centr"],
}
CATEGORY_VARIANTS = {
    "Repair": ["Repair", "repair", "REPAIR", "Fix", "Repair - urgent", "breakdown"],
    "Installation": ["Installation", "install", "INSTALL", "New install"],
    "Inspection": ["Inspection", "inspect", "INSPECT", "Survey"],
    "Maintenance": ["Maintenance", "PM", "preventive maintenance", "planned maintenance"],
    "Call-out": ["Call-out", "Call out", "CALLOUT", "Emergency"],
}
PRIORITY_VARIANTS = {
    "Critical": ["Critical", "P1", "1", "URGENT", "critical"],
    "High": ["High", "P2", "2", "HIGH"],
    "Medium": ["Medium", "P3", "3", "med", "Normal"],
    "Low": ["Low", "P4", "4", "low"],
}
STATUS_VARIANTS = {
    "Open": ["Open", "open", "NEW", "Logged"],
    "In Progress": ["In Progress", "in-progress", "WIP", "Working"],
    "On Hold": ["On Hold", "hold", "Waiting"],
    "Closed": ["Closed", "closed", "Done", "Complete", "Resolved"],
    "Cancelled": ["Cancelled", "canceled", "Void"],
}
SLA_BY_PRIORITY = {"Critical": 8, "High": 24, "Medium": 72, "Low": 120}

TITLE_FILL = PatternFill("solid", fgColor="1F4E79")
TITLE_FONT = Font(color="FFFFFF", bold=True, size=14)
SUBTITLE_FONT = Font(italic=True, color="1F4E79")
HEADER_FILL = PatternFill("solid", fgColor="D6DCE4")
HEADER_FONT = Font(bold=True)


def month_end(year: int, month: int) -> date:
    if month == 12:
        return date(year, 12, 31)
    return date(year, month + 1, 1) - timedelta(days=1)


def messy_date(value: date, rng: random.Random, as_excel_date: bool) -> object:
    """Return a date in one of several formats found in copied trackers."""
    if as_excel_date:
        return datetime(value.year, value.month, value.day)
    choice = rng.choice(
        [
            value.isoformat(),
            value.strftime("%d/%m/%Y"),
            value.strftime("%d-%m-%Y"),
            value.strftime("%d %b %Y"),
            value.strftime("%d-%b-%Y"),
            (datetime(value.year, value.month, value.day) - datetime(1899, 12, 30)).days,
        ]
    )
    return choice


def messy_name(name: str, rng: random.Random) -> str:
    style = rng.choice(["clean", "upper", "lower", "spaces"])
    if style == "upper":
        return name.upper()
    if style == "lower":
        return name.lower()
    if style == "spaces":
        return f"  {name}  "
    return name


def pick_status(opened: date, month_end_date: date, rng: random.Random) -> str:
    # Later in the half-year, more jobs remain open so the backlog is visible.
    age = (month_end_date - opened).days
    roll = rng.random()
    if roll < 0.06:
        return "Cancelled"
    if age < 6 and roll < 0.55:
        return rng.choice(["Open", "In Progress", "On Hold"])
    if roll < 0.18:
        return rng.choice(["Open", "In Progress", "On Hold"])
    return "Closed"


def build_jobs(rng: random.Random) -> dict[str, list[dict]]:
    jobs_by_sheet: dict[str, list[dict]] = {month["sheet"]: [] for month in MONTHS}
    sequence = 1
    for month in MONTHS:
        start = date(month["year"], month["month"], 1)
        end = month_end(month["year"], month["month"])
        count = rng.randint(78, 92)
        for _ in range(count):
            opened = start + timedelta(days=rng.randint(0, (end - start).days))
            status = pick_status(opened, end, rng)
            closed = None
            priority = rng.choices(PRIORITIES, weights=[8, 22, 45, 25], k=1)[0]
            if status == "Closed":
                # Date-only tracker: duration is in whole days. Keep most
                # Critical and High jobs short enough that SLA can be met.
                max_days = {"Critical": 1, "High": 2, "Medium": 5, "Low": 8}[priority]
                closed = opened + timedelta(days=rng.randint(0, max_days))
            elif status == "Cancelled":
                closed = opened + timedelta(days=rng.randint(0, 3))
            region = rng.choice(REGIONS)
            category = rng.choice(CATEGORIES)
            technician = rng.choice(TECHNICIANS)
            sla = SLA_BY_PRIORITY[priority]
            jobs_by_sheet[month["sheet"]].append(
                {
                    "job_id": f"FS-2025-{sequence:04d}",
                    "opened": opened,
                    "closed": closed,
                    "region": region,
                    "category": category,
                    "priority": priority,
                    "status": status,
                    "technician": technician,
                    "sla_hours": sla,
                    "notes": rng.choice(["", "", "Parts ordered", "Customer unavailable", "Follow-up booked"]),
                }
            )
            sequence += 1
    return jobs_by_sheet


def write_title(sheet: Worksheet, title_rows: int, month_label: str, column_count: int) -> int:
    """Write a merged banner and return the header row number (1-based)."""
    last_col = get_column_letter(column_count)
    sheet.merge_cells(f"A1:{last_col}1")
    title = sheet["A1"]
    title.value = "Field Service Job Tracker"
    title.font = TITLE_FONT
    title.fill = TITLE_FILL
    title.alignment = Alignment(horizontal="left", vertical="center")
    sheet.row_dimensions[1].height = 22

    sheet.merge_cells(f"A2:{last_col}2")
    subtitle = sheet["A2"]
    subtitle.value = f"{month_label} extract  |  regional operations  |  unofficial working copy"
    subtitle.font = SUBTITLE_FONT

    header_row = 3
    if title_rows >= 3:
        sheet.merge_cells(f"A3:{last_col}3")
        sheet["A3"].value = "Do not paste over formulae. Dates may be typed or picked."
        header_row = 4
    return header_row


def write_month_sheet(workbook: Workbook, month: dict, jobs: list[dict], rng: random.Random) -> None:
    sheet = workbook.create_sheet(month["sheet"])
    headers = month["headers"]
    header_row = write_title(sheet, month["title_rows"], month["sheet"], len(headers))

    for col, header in enumerate(headers, start=1):
        cell = sheet.cell(header_row, col, header)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL

    excel_row = header_row + 1
    written_jobs = []
    for index, job in enumerate(jobs):
        if index > 0 and index % 17 == 0:
            excel_row += 1  # blank spacer row

        use_excel_date = rng.random() < 0.45
        opened_value = messy_date(job["opened"], rng, use_excel_date)
        closed_value = messy_date(job["closed"], rng, use_excel_date) if job["closed"] else None
        sla_value = job["sla_hours"] if rng.random() > 0.12 else None
        job_id_value = f"  {job['job_id'].lower()}  " if rng.random() < 0.15 else job["job_id"]

        values = [
            job_id_value,
            opened_value,
            closed_value,
            rng.choice(REGION_VARIANTS[job["region"]]),
            rng.choice(CATEGORY_VARIANTS[job["category"]]),
            rng.choice(PRIORITY_VARIANTS[job["priority"]]),
            rng.choice(STATUS_VARIANTS[job["status"]]),
            messy_name(job["technician"], rng),
            sla_value,
            job["notes"],
        ]
        for col, value in enumerate(values, start=1):
            sheet.cell(excel_row, col, value)
        written_jobs.append(values)
        excel_row += 1

        # Occasional exact duplicate of the previous job row.
        if rng.random() < 0.04:
            for col, value in enumerate(values, start=1):
                sheet.cell(excel_row, col, value)
            excel_row += 1

    # Totals footer that a pivot would otherwise treat as a job.
    sheet.cell(excel_row + 1, 1, "Total")
    sheet.cell(excel_row + 1, 2, len(jobs))

    for col in range(1, len(headers) + 1):
        sheet.column_dimensions[get_column_letter(col)].width = 16


def write_lookup_sheet(workbook: Workbook) -> None:
    sheet = workbook.create_sheet("Lookups")
    sheet["A1"] = "Region list"
    sheet["B1"] = "Category list"
    for index, region in enumerate(REGIONS, start=2):
        sheet.cell(index, 1, region)
    for index, category in enumerate(CATEGORIES, start=2):
        sheet.cell(index, 2, category)


def write_notes_sheet(workbook: Workbook) -> None:
    sheet = workbook.create_sheet("Notes")
    sheet["A1"] = "Tracker notes"
    sheet["A2"] = "Each month was copied from the previous tab, so headers drift."
    sheet["A3"] = "Closed dates are sometimes typed as text."
    sheet["A4"] = "This sheet is not a job list and should be ignored by the model."


def generate_workbook(output_path: Path, seed: int = 2025) -> Path:
    rng = random.Random(seed)
    jobs_by_sheet = build_jobs(rng)
    workbook = Workbook()
    # Drop the default sheet created by openpyxl.
    default = workbook.active
    workbook.remove(default)

    for month in MONTHS:
        write_month_sheet(workbook, month, jobs_by_sheet[month["sheet"]], rng)

    write_lookup_sheet(workbook)
    write_notes_sheet(workbook)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(output_path)
    return output_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate the messy field-service workbook.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--seed", type=int, default=2025)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    path = generate_workbook(args.output, seed=args.seed)
    print(f"Wrote {path}")


if __name__ == "__main__":
    main()

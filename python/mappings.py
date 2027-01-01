"""Canonical values and alias maps used to standardise free-text fields.

The messy workbook uses inconsistent spelling, casing, abbreviations, and
punctuation. Every alias is stored in lowercase after whitespace is collapsed,
so lookups stay stable when a later month introduces another variant of the
same label.
"""

from __future__ import annotations

import re
from typing import Iterable

# Target labels written to the dimension tables.
REGIONS = ("Central", "East", "North", "South", "West")
CATEGORIES = ("Call-out", "Inspection", "Installation", "Maintenance", "Repair")
PRIORITIES = ("Critical", "High", "Medium", "Low")
STATUSES = ("Open", "In Progress", "On Hold", "Closed", "Cancelled")

# Default SLA targets in hours, used when the sheet leaves SLA Hours blank.
SLA_HOURS_BY_PRIORITY = {
    "Critical": 8,
    "High": 24,
    "Medium": 72,
    "Low": 120,
}

# Sort orders keep slicers and charts in a useful operational sequence
# rather than alphabetical order.
PRIORITY_SORT = {name: index for index, name in enumerate(PRIORITIES, start=1)}
STATUS_SORT = {name: index for index, name in enumerate(STATUSES, start=1)}
REGION_SORT = {name: index for index, name in enumerate(REGIONS, start=1)}
CATEGORY_SORT = {name: index for index, name in enumerate(CATEGORIES, start=1)}

OPEN_STATUSES = frozenset({"Open", "In Progress", "On Hold"})
CLOSED_STATUSES = frozenset({"Closed"})
CANCELLED_STATUSES = frozenset({"Cancelled"})

# Header aliases found across monthly tabs. Keys are canonical field names.
COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "job_id": ("job id", "jobid", "job_id", "ticket id", "ticket", "id"),
    "opened": (
        "opened",
        "date opened",
        "opened date",
        "open date",
        "created",
        "created date",
        "logged",
    ),
    "closed": (
        "closed",
        "date closed",
        "closed date",
        "close date",
        "completed",
        "completed date",
    ),
    "region": ("region", "area", "territory"),
    "category": ("category", "job type", "type", "work type", "job category"),
    "priority": ("priority", "prio", "severity"),
    "status": ("status", "job status", "state"),
    "technician": ("technician", "assigned to", "assignee", "engineer", "tech"),
    "sla_hours": ("sla hours", "sla", "sla hrs", "target hours", "sla target"),
    "notes": ("notes", "comments", "comment", "remarks"),
}

REGION_ALIASES = {
    "central": "Central",
    "centr": "Central",
    "c": "Central",
    "east": "East",
    "e": "East",
    "north": "North",
    "n": "North",
    "nrth": "North",
    "north region": "North",
    "south": "South",
    "s": "South",
    "west": "West",
    "w": "West",
}

CATEGORY_ALIASES = {
    "repair": "Repair",
    "repairs": "Repair",
    "fix": "Repair",
    "breakdown": "Repair",
    "installation": "Installation",
    "install": "Installation",
    "new install": "Installation",
    "inspection": "Inspection",
    "inspect": "Inspection",
    "survey": "Inspection",
    "maintenance": "Maintenance",
    "pm": "Maintenance",
    "preventive maintenance": "Maintenance",
    "planned maintenance": "Maintenance",
    "call-out": "Call-out",
    "call out": "Call-out",
    "callout": "Call-out",
    "emergency": "Call-out",
}

PRIORITY_ALIASES = {
    "critical": "Critical",
    "p1": "Critical",
    "1": "Critical",
    "urgent": "Critical",
    "high": "High",
    "p2": "High",
    "2": "High",
    "medium": "Medium",
    "med": "Medium",
    "p3": "Medium",
    "3": "Medium",
    "normal": "Medium",
    "low": "Low",
    "p4": "Low",
    "4": "Low",
}

STATUS_ALIASES = {
    "open": "Open",
    "new": "Open",
    "logged": "Open",
    "in progress": "In Progress",
    "in-progress": "In Progress",
    "wip": "In Progress",
    "working": "In Progress",
    "on hold": "On Hold",
    "hold": "On Hold",
    "waiting": "On Hold",
    "closed": "Closed",
    "done": "Closed",
    "complete": "Closed",
    "completed": "Closed",
    "resolved": "Closed",
    "cancelled": "Cancelled",
    "canceled": "Cancelled",
    "void": "Cancelled",
}


def collapse_whitespace(value: object) -> str:
    """Return a stripped string with internal whitespace collapsed."""
    if value is None:
        return ""
    text = str(value).replace("\u00a0", " ").strip()
    if text.lower() in {"nan", "none", "nat"}:
        return ""
    return re.sub(r"\s+", " ", text)


def normalise_key(value: object) -> str:
    """Lowercase a label and strip punctuation used only as decoration."""
    text = collapse_whitespace(value).lower()
    text = text.replace("_", " ").replace(".", " ")
    text = re.sub(r"[()]", " ", text)
    return collapse_whitespace(text)


def lookup(alias_map: dict[str, str], value: object, default: str = "Unknown") -> str:
    """Map a messy label onto a canonical value."""
    key = normalise_key(value)
    if not key:
        return default
    if key in alias_map:
        return alias_map[key]
    # Drop a trailing qualifier such as "repair - urgent" or "north region".
    head = re.split(r"\s[-/:]\s", key, maxsplit=1)[0]
    if head in alias_map:
        return alias_map[head]
    return default


def header_to_field(header: object) -> str | None:
    """Return the canonical field name for a source header, if recognised."""
    key = normalise_key(header)
    if not key:
        return None
    for field, aliases in COLUMN_ALIASES.items():
        if key in aliases:
            return field
    return None


def standardise_job_id(value: object) -> str:
    """Normalise job identifiers such as ' fs-2025-0012 ' to 'FS-2025-0012'."""
    text = collapse_whitespace(value).upper().replace(" ", "")
    return text


def standardise_person_name(value: object) -> str:
    """Title-case a technician name while keeping short particles readable."""
    text = collapse_whitespace(value)
    if not text:
        return "Unassigned"
    parts = []
    for part in text.split(" "):
        if part.lower() in {"da", "de", "van", "von"}:
            parts.append(part.lower())
        else:
            parts.append(part[:1].upper() + part[1:].lower() if part else part)
    return " ".join(parts)


def is_blank_row(values: Iterable[object]) -> bool:
    """True when every cell in the row is empty after trimming."""
    return all(collapse_whitespace(value) == "" for value in values)


def is_totals_label(value: object) -> bool:
    """True for footer labels such as 'Total' or 'Grand Total'."""
    key = normalise_key(value)
    return key in {"total", "totals", "grand total", "sum"}

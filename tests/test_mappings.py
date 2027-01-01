"""Tests for label standardisation helpers."""

from python.mappings import (
    header_to_field,
    lookup,
    REGION_ALIASES,
    CATEGORY_ALIASES,
    PRIORITY_ALIASES,
    STATUS_ALIASES,
    standardise_job_id,
    standardise_person_name,
    is_blank_row,
    is_totals_label,
)


def test_region_aliases_collapse_common_variants():
    assert lookup(REGION_ALIASES, "NORTH") == "North"
    assert lookup(REGION_ALIASES, "N.") == "North"
    assert lookup(REGION_ALIASES, "North Region") == "North"
    assert lookup(REGION_ALIASES, "Nrth") == "North"


def test_category_aliases_handle_free_text():
    assert lookup(CATEGORY_ALIASES, "Repair - urgent") == "Repair"
    assert lookup(CATEGORY_ALIASES, "PM") == "Maintenance"
    assert lookup(CATEGORY_ALIASES, "call out") == "Call-out"
    assert lookup(CATEGORY_ALIASES, "install") == "Installation"


def test_priority_and_status_aliases():
    assert lookup(PRIORITY_ALIASES, "P1") == "Critical"
    assert lookup(PRIORITY_ALIASES, "urgent") == "Critical"
    assert lookup(STATUS_ALIASES, "WIP") == "In Progress"
    assert lookup(STATUS_ALIASES, "Done") == "Closed"
    assert lookup(STATUS_ALIASES, "canceled") == "Cancelled"


def test_unknown_labels_become_unknown():
    assert lookup(REGION_ALIASES, "Atlantis") == "Unknown"
    assert lookup(REGION_ALIASES, "") == "Unknown"


def test_header_aliases_cover_monthly_drift():
    assert header_to_field("JobID") == "job_id"
    assert header_to_field("Ticket ID") == "job_id"
    assert header_to_field("Date Opened") == "opened"
    assert header_to_field("Assigned To") == "technician"
    assert header_to_field("SLA Hrs") == "sla_hours"
    assert header_to_field("not a column") is None


def test_job_id_and_name_standardising():
    assert standardise_job_id("  fs-2025-0012  ") == "FS-2025-0012"
    assert standardise_person_name("  ALEX MORGAN ") == "Alex Morgan"
    assert standardise_person_name("") == "Unassigned"


def test_blank_and_totals_detection():
    assert is_blank_row([None, "", "  "])
    assert not is_blank_row(["FS-1", None])
    assert is_totals_label("Grand Total")
    assert not is_totals_label("FS-2025-0001")

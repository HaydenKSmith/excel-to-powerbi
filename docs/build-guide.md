# Build the Power BI report

Power BI Desktop runs on Windows. The files in this repository are text, so
they can be reviewed anywhere. Opening, refreshing, and checking visuals still
has to happen in Desktop.

## What is already in the repository

- `sample_data/field_service_jobs.xlsx` — the messy monthly tracker
- `powerquery/` — one M script per cleaning step
- `dax/measures.dax` — commented measures
- `powerbi/FieldServiceJobs.pbip` — a Power BI Project with TMDL and a PBIR report

The PBIP report JSON was checked with Microsoft's `powerbi-report-author`
validator. The project has **not** been opened in Power BI Desktop here,
because Desktop is not available on Linux. Treat the first Windows open as
the real acceptance check.

## Open the project

1. Clone or copy this repository to a Windows machine.
2. Install Power BI Desktop.
3. Open `powerbi/FieldServiceJobs.pbip`.
4. If Desktop asks you to enable preview features for PBIP, TMDL, or PBIR,
   enable them and restart Desktop.
5. Open **Transform data**.
6. Edit the `WorkbookPath` parameter so it is the absolute path to
   `sample_data/field_service_jobs.xlsx`.
7. Choose **Close & Apply**, then **Refresh**.

On first refresh, approve access to the local Excel file if Desktop prompts.

## If you would rather build the model by hand

1. Create a new Power BI Desktop file.
2. Create a text parameter named `WorkbookPath`.
3. Create blank queries and paste each file from `powerquery/` in numeric order.
   Name each query after the file, without the number prefix:
   `fnParseDate`, `fnStandardiseLabel`, `fnCleanJobSheet`, `JobsCombined`,
   `FactJob`, `DimRegion`, `DimCategory`, `DimPriority`, `DimStatus`,
   `DimTechnician`, `DimDate`.
4. Disable load for the functions and for `JobsCombined`.
5. In Model view, create relationships:
   - `FactJob[region_key]` → `DimRegion[region_key]`
   - `FactJob[category_key]` → `DimCategory[category_key]`
   - `FactJob[priority_key]` → `DimPriority[priority_key]`
   - `FactJob[status_key]` → `DimStatus[status_key]`
   - `FactJob[technician_key]` → `DimTechnician[technician_key]`
   - `FactJob[opened_date]` → `DimDate[date]` (active)
   - `FactJob[closed_date]` → `DimDate[date]` (inactive)
6. Mark `DimDate` as a date table on `DimDate[date]`.
7. Sort `DimDate[month_year]` by `month_year_sort`, `month_name` by
   `month_number`, and the label columns on the other dimensions by
   `sort_order`.
8. Create the measures in `dax/measures.dax`.
9. Build the three pages described in `docs/dashboard-layout.md`.

## Checks after refresh

- `FactJob` has one row per job id.
- Region, category, priority, and status slicers show the canonical labels,
  not the free-text variants from the workbook.
- `Lookups` and `Notes` do not appear as job rows.
- Open jobs contribute to Backlog; cancelled jobs do not.
- SLA Met % is calculated only from closed jobs with a turnaround value.

## Date policy

Slash dates such as `03/04/2025` are read as day-first: 3 April 2025. The
Power Query culture is `en-GB` for the same reason.

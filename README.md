# excel-to-powerbi

Turning a messy Excel operations tracker into a clean star-schema model and a Power BI dashboard.

![Overview page of the Power BI dashboard](docs/images/screens/overview.png)

## Quick start on Windows

Python 3.10 or later is required ([python.org](https://www.python.org/downloads/)).

Double-click `run.bat` in the repository folder. It creates a virtual environment in `.venv`, installs the requirements, regenerates the messy sample workbook, and runs the Python cleaning pipeline that mirrors the Power Query steps.

When it finishes, open the cleaned tables in `output\`. To see the dashboard, open `powerbi\FieldServiceJobs.pbip` in Power BI Desktop as described below.

The rest of this README describes the project in detail, including manual setup for Windows, Linux and macOS.

A regional field-service team keeps one workbook for job tracking. Each month is a separate tab. Headers drift, dates are typed in several formats, region and category names are free text, and blank rows, totals footers, and duplicate job ids sit in the same sheets. Pivot charts built directly on that workbook break as soon as the next month is copied in.

This project shows a repeatable path from that workbook to a refreshable model:

1. **Clean** the monthly tabs in Power Query.
2. **Model** the result as a star schema.
3. **Measure** volume, turnaround, backlog, and SLA with DAX.
4. **Report** those measures on three dashboard pages.

The pandas pipeline in `python/` is a reference implementation of the same cleaning rules. Its tests run on Linux. Power BI Desktop is required to open the `.pbip` project, and Desktop runs on Windows.

## Before and after

| Before | After |
| --- | --- |
| One workbook, one tab per month, copied forward by hand | One refresh reads every job tab |
| Title banners and merged header rows | Header row detected under the banner |
| `NORTH`, `N.`, `North Region` | `North` |
| `PM`, `fix`, `call out` | `Maintenance`, `Repair`, `Call-out` |
| Dates as Excel serials, `15/03/2025`, `15 Mar 2025` | Real date columns |
| Duplicate job ids and `Total` footer rows | One row per job |
| Pivot charts rebuilt each month | Star schema, measures, and report pages |

## Scenario

The tracker records field-service jobs: repairs, installations, inspections, maintenance, and call-outs. Each job has an opened date, an optional closed date, a region, a category, a priority, a status, a technician, and sometimes an SLA target in hours.

The generated workbook covers January to June 2025 and includes the usual mess:

- merged title rows
- different sheet names (`Jan 2025`, `Feb-2025`, `March`)
- different column headers from month to month
- mixed date formats
- inconsistent region, category, priority, and status labels
- blank spacer rows and totals footers
- duplicate rows
- `Lookups` and `Notes` sheets that are not job lists

Slash dates such as `03/04/2025` are read as **day-first** (3 April 2025). The Power Query culture is `en-GB` for the same reason.

Turnaround is derived from dates, because the tracker does not store times. A job closed on the opened date counts as 4 hours. Each extra calendar day adds 24 hours. Default SLA targets are 8 / 24 / 72 / 120 hours for Critical / High / Medium / Low.

## Project layout

```
excel-to-powerbi/
├── sample_data/
│   ├── generate_messy_workbook.py
│   └── field_service_jobs.xlsx
├── powerquery/                 # M scripts, one cleaning step per file
├── dax/measures.dax
├── python/                     # pandas reference implementation
├── tests/
├── powerbi/
│   ├── FieldServiceJobs.pbip
│   ├── FieldServiceJobs.SemanticModel/
│   └── FieldServiceJobs.Report/
├── docs/
│   ├── build-guide.md
│   ├── dashboard-layout.md
│   └── images/
├── scripts/                    # writes the PBIP files and wireframes
├── requirements.txt
└── README.md
```

## Star schema

![Star schema](docs/images/star-schema.png)

| Table | Grain | Role |
| --- | --- | --- |
| `FactJob` | One row per job | Volume, turnaround, SLA, backlog age |
| `DimDate` | One row per day | Month, quarter, year. Active relationship on opened date |
| `DimRegion` | One row per region | Canonical region labels |
| `DimCategory` | One row per category | Canonical work types |
| `DimPriority` | One row per priority | Critical to Low |
| `DimStatus` | One row per status | Open through Cancelled |
| `DimTechnician` | One row per technician | Standardised names |

`Jobs Closed` applies the selected `DimDate` dates to `closed_date` with `TREATAS`. There is no second relationship between the two tables, because open jobs have no closed date and that relationship would add a blank entry to date slicers.

## Dashboard pages

The report has three pages: Overview, Backlog, and SLA and turnaround. Layout notes and wireframes are in [docs/dashboard-layout.md](docs/dashboard-layout.md).

The screenshots below come from Power BI Desktop after refreshing the sample workbook in `sample_data/`.

### Overview

Job volumes by month, SLA performance by region, and job counts by category.

![Overview page](docs/images/screens/overview.png)

### Backlog

Open jobs by region and status, along with backlog age and critical open jobs.

![Backlog page](docs/images/screens/backlog.png)

### SLA and turnaround

SLA met % by month, turnaround hours by category, and a priority-by-category breakdown.

![SLA and turnaround page](docs/images/screens/sla-turnaround.png)

The original wireframe for the Overview page is still at [docs/images/overview-wireframe.png](docs/images/overview-wireframe.png).

## Open the Power BI project on Windows

The `.pbip` file opens in **Power BI Desktop on Windows**. It does not open in a browser, and Desktop is not available on Linux.

1. Copy this repository to a Windows machine.
2. Open `powerbi/FieldServiceJobs.pbip` in Power BI Desktop.
3. Enable PBIP / TMDL / PBIR preview features if Desktop asks.
4. In Power Query, set `WorkbookPath` to the absolute path of `sample_data/field_service_jobs.xlsx`.
5. Refresh.

The report JSON was checked with Microsoft's PBIR validator. The project has not been opened in Desktop in this environment, so the first Windows refresh is the acceptance check. If you prefer to paste the queries yourself, follow [docs/build-guide.md](docs/build-guide.md).

## Run the Python checks

```bash
python -m pip install -r requirements.txt
python sample_data/generate_messy_workbook.py
pytest -q
python -m python.run_pipeline
```

`generate_messy_workbook.py` rewrites `sample_data/field_service_jobs.xlsx`. The pipeline writes cleaned fact and dimension tables to `output/`.

GitHub Actions runs the same tests on push and pull request.

## Cleaning steps

Power Query and pandas follow the same sequence:

1. Read the workbook and keep sheets that contain a job-id header.
2. Find the header row beneath the title banner.
3. Rename columns through an alias map (`JobID`, `Ticket ID`, `Date Opened`, and so on).
4. Drop blank rows, totals footers, and rows with no job id.
5. Standardise labels, parse dates, and fill missing SLA hours from priority.
6. Deduplicate on job id, keeping the last occurrence.
7. Build dimensions and replace labels with keys.

Each Power Query step is a commented file in `powerquery/`. Paste order is listed in [powerquery/README.md](powerquery/README.md).

## Measures

The commented DAX is in [dax/measures.dax](dax/measures.dax). The main ones:

| Measure | Meaning |
| --- | --- |
| Job Count | Jobs in the current filter context |
| Backlog | Open, In Progress, or On Hold |
| Jobs Closed | Closed jobs, filtered by closed date |
| Avg Turnaround Hours | Mean turnaround for closed jobs |
| SLA Met % | Closed jobs that finished within the SLA target |
| Avg Backlog Age Days | Mean age of open jobs at the snapshot date |
| Critical Open Jobs | Open jobs with Critical priority |

## Regenerating project files

```bash
python scripts/write_pbip.py
python scripts/write_wireframes.py
```

`write_pbip.py` rebuilds the TMDL model and PBIR report from `powerquery/` and `dax/measures.dax`. It also writes the report theme and keeps the identifiers of an existing project.

## Related projects

- [excel-to-sql-pipeline](https://github.com/HaydenKSmith/excel-to-sql-pipeline): Load messy Excel workbooks into a validated SQLite or PostgreSQL database.
- [excel-report-automation](https://github.com/HaydenKSmith/excel-report-automation): Consolidate weekly site timesheets from several Excel workbooks into one validated master workbook.
- [weekly-email-report](https://github.com/HaydenKSmith/weekly-email-report): Build a weekly operations summary with charts and email it on a schedule.

## License

MIT. See [LICENSE](LICENSE).

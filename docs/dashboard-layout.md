# Dashboard layout

The report has three pages. Wireframes are in `docs/images/`. They show
placement and measure names. They are not screenshots from Power BI Desktop.

Each page has a dark navy header with a title and subtitle, followed by a row of dropdown filters, a row of headline cards and two rows of charts and tables. The custom report theme is generated with the project.

## Page 1 — Overview

Purpose: monthly volume, backlog, and SLA at a glance.

| Area | Visual | Fields |
| --- | --- | --- |
| Filters | Dropdown slicers | `DimDate[month_year]`, `DimRegion[region]`, `DimCategory[category]` |
| Headline | Cards | Job Count, Backlog, SLA Met %, Avg Turnaround Hours |
| Middle left | Line chart | Jobs Opened by `month_year` |
| Middle right | Bar chart | SLA Met % by region |
| Bottom left | Column chart | Job Count by category |
| Bottom right | Table | Region, Job Count, Backlog, SLA Met %, Avg Turnaround Hours |

![Overview wireframe](images/overview-wireframe.png)

## Page 2 — Backlog

Purpose: what is still open, how old it is, and where it sits.

| Area | Visual | Fields |
| --- | --- | --- |
| Filters and headline | Dropdown slicers, then cards | Region, Priority, Backlog, Avg Backlog Age Days, Backlog Over 7 Days, Critical Open Jobs |
| Middle left | Bar chart | Backlog by region |
| Middle right | Column chart | Open Jobs by status |
| Bottom | Table | Region, category, priority, Backlog, Avg Backlog Age Days |

![Backlog wireframe](images/backlog-wireframe.png)

## Page 3 — SLA and turnaround

Purpose: whether closed jobs met the target, and how long they took.

| Area | Visual | Fields |
| --- | --- | --- |
| Filters and headline | Dropdown slicers, then cards | Month, Priority, SLA Met %, SLA Missed Jobs, Median Turnaround Hours |
| Middle left | Line chart | SLA Met % by month |
| Middle right | Bar chart | Avg Turnaround Hours by category |
| Bottom | Table | Priority, category, Closed Jobs, SLA Met %, Avg Turnaround Hours |

![SLA wireframe](images/sla-wireframe.png)

## Model diagram

![Star schema](images/star-schema.png)

Turnaround is derived from dates, not timestamps. A job closed on the opened
date counts as 4 hours. Each extra calendar day adds 24 hours. SLA targets
are 8 hours for Critical, 24 for High, 72 for Medium, and 120 for Low, unless
the sheet already stores a positive SLA Hours value.

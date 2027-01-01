# Power Query scripts

These `.pq` files are the cleaning steps for Power BI Desktop. They are plain
text so they can be reviewed without opening the workbook.

Paste them in numeric order. Function queries (`fnParseDate`,
`fnStandardiseLabel`, `fnCleanJobSheet`) must exist before `JobsCombined`.
Dimension queries read `JobsCombined`. `FactJob` reads the dimensions.

| File | Query name | Load |
| --- | --- | --- |
| `00_WorkbookPath.pq` | `WorkbookPath` | Parameter |
| `01_fnParseDate.pq` | `fnParseDate` | Function, do not load |
| `02_fnStandardiseLabel.pq` | `fnStandardiseLabel` | Function, do not load |
| `03_fnCleanJobSheet.pq` | `fnCleanJobSheet` | Function, do not load |
| `04_JobsCombined.pq` | `JobsCombined` | Staging, disable load |
| `05_FactJob.pq` | `FactJob` | Load |
| `06_DimRegion.pq` | `DimRegion` | Load |
| `07_DimCategory.pq` | `DimCategory` | Load |
| `08_DimPriority.pq` | `DimPriority` | Load |
| `09_DimStatus.pq` | `DimStatus` | Load |
| `10_DimTechnician.pq` | `DimTechnician` | Load |
| `11_DimDate.pq` | `DimDate` | Load |

Set `WorkbookPath` to the absolute path of `sample_data/field_service_jobs.xlsx`
before refreshing. The same M is embedded in the PBIP semantic model.

These queries were written to match the pandas pipeline. They have not been
executed in Power Query on this Linux environment.

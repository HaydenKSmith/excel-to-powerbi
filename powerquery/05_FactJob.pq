// Fact table: one row per job, with surrogate keys for each dimension.
// Disable load on JobsCombined after this query is in place, or keep it as
// a staging query with load disabled.
let
    Source = JobsCombined,
    AddJobKey = Table.AddIndexColumn(Source, "job_key", 1, 1, Int64.Type),
    MergeRegion = Table.NestedJoin(AddJobKey, {"region"}, DimRegion, {"region"}, "RegionJoin", JoinKind.LeftOuter),
    ExpandRegion = Table.ExpandTableColumn(MergeRegion, "RegionJoin", {"region_key"}, {"region_key"}),
    MergeCategory = Table.NestedJoin(ExpandRegion, {"category"}, DimCategory, {"category"}, "CategoryJoin", JoinKind.LeftOuter),
    ExpandCategory = Table.ExpandTableColumn(MergeCategory, "CategoryJoin", {"category_key"}, {"category_key"}),
    MergePriority = Table.NestedJoin(ExpandCategory, {"priority"}, DimPriority, {"priority"}, "PriorityJoin", JoinKind.LeftOuter),
    ExpandPriority = Table.ExpandTableColumn(MergePriority, "PriorityJoin", {"priority_key"}, {"priority_key"}),
    MergeStatus = Table.NestedJoin(ExpandPriority, {"status"}, DimStatus, {"status"}, "StatusJoin", JoinKind.LeftOuter),
    ExpandStatus = Table.ExpandTableColumn(MergeStatus, "StatusJoin", {"status_key"}, {"status_key"}),
    MergeTech = Table.NestedJoin(ExpandStatus, {"technician"}, DimTechnician, {"technician"}, "TechJoin", JoinKind.LeftOuter),
    ExpandTech = Table.ExpandTableColumn(MergeTech, "TechJoin", {"technician_key"}, {"technician_key"}),
    OpenedKey = Table.AddColumn(ExpandTech, "opened_date_key", each Date.Year([opened_date]) * 10000 + Date.Month([opened_date]) * 100 + Date.Day([opened_date]), Int64.Type),
    ClosedKey = Table.AddColumn(
        OpenedKey,
        "closed_date_key",
        each if [closed_date] = null then null else Date.Year([closed_date]) * 10000 + Date.Month([closed_date]) * 100 + Date.Day([closed_date]),
        Int64.Type
    ),
    Selected = Table.SelectColumns(
        ClosedKey,
        {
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
            "notes"
        }
    )
in
    Selected

// Region dimension built from the cleaned job list.
let
    Source = Table.Distinct(Table.SelectColumns(JobsCombined, {"region"})),
    Sorted = Table.Sort(Source, {{"region", Order.Ascending}}),
    WithKey = Table.AddIndexColumn(Sorted, "region_key", 1, 1, Int64.Type),
    WithSort = Table.AddColumn(
        WithKey,
        "sort_order",
        each
            if [region] = "Central" then 1
            else if [region] = "East" then 2
            else if [region] = "North" then 3
            else if [region] = "South" then 4
            else if [region] = "West" then 5
            else 99,
        Int64.Type
    ),
    Reordered = Table.ReorderColumns(WithSort, {"region_key", "region", "sort_order"})
in
    Reordered

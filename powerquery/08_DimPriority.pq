// Priority dimension. sort_order keeps Critical above Low in slicers.
let
    Source = Table.Distinct(Table.SelectColumns(JobsCombined, {"priority"})),
    WithKey = Table.AddIndexColumn(Source, "priority_key", 1, 1, Int64.Type),
    WithSort = Table.AddColumn(
        WithKey,
        "sort_order",
        each
            if [priority] = "Critical" then 1
            else if [priority] = "High" then 2
            else if [priority] = "Medium" then 3
            else if [priority] = "Low" then 4
            else 99,
        Int64.Type
    ),
    Sorted = Table.Sort(WithSort, {{"sort_order", Order.Ascending}}),
    Rekeyed = Table.RemoveColumns(Sorted, {"priority_key"}),
    WithNewKey = Table.AddIndexColumn(Rekeyed, "priority_key", 1, 1, Int64.Type),
    Reordered = Table.ReorderColumns(WithNewKey, {"priority_key", "priority", "sort_order"})
in
    Reordered

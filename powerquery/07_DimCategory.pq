// Category dimension built from the cleaned job list.
let
    Source = Table.Distinct(Table.SelectColumns(JobsCombined, {"category"})),
    WithKey = Table.AddIndexColumn(Table.Sort(Source, {{"category", Order.Ascending}}), "category_key", 1, 1, Int64.Type),
    WithSort = Table.AddColumn(
        WithKey,
        "sort_order",
        each
            if [category] = "Call-out" then 1
            else if [category] = "Inspection" then 2
            else if [category] = "Installation" then 3
            else if [category] = "Maintenance" then 4
            else if [category] = "Repair" then 5
            else 99,
        Int64.Type
    ),
    Reordered = Table.ReorderColumns(WithSort, {"category_key", "category", "sort_order"})
in
    Reordered

// Parses mixed date cells from the monthly tabs.
// Policy: slash dates are day-first (en-GB), matching the pandas reference.
// Excel serial numbers and typed date cells are accepted as well.
(value as any) as nullable date =>
let
    Result =
        if value = null then
            null
        else if Value.Is(value, type date) then
            Date.From(value)
        else if Value.Is(value, type datetime) or Value.Is(value, type datetimezone) then
            Date.From(value)
        else if Value.Is(value, type number) then
            // Power Query treats Excel serials as numbers or datetimes
            // depending on the cell type. Date.From handles both.
            try Date.From(value) otherwise null
        else
            let
                TextValue = Text.Trim(Text.From(value)),
                Parsed =
                    if TextValue = "" then
                        null
                    else
                        try Date.FromText(TextValue, [Format = "yyyy-MM-dd"])
                        otherwise try Date.FromText(TextValue, [Culture = "en-GB"])
                        otherwise try Date.From(Number.FromText(TextValue))
                        otherwise null
            in
                Parsed
in
    Result

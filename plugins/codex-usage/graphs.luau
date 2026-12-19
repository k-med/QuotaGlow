-- The reader returns equal time bins, with false for periods without a reading.
-- Separate columns keep missing data distinct from a measured zero at the baseline.
local function label(value, size, color, weight)
  return ui.label({text = value, fontSize = size, color = color or "on_surface_variant", fontWeight = weight or "normal"})
end

local function plot(chart, color)
  local height = 64
  local bars = {}
  for _, point in ipairs(chart.bins) do
    local parts = {}
    local tip = "No reading"
    if point then
      local h = math.max(2, math.min(height, math.floor(height * point.value / chart.scale + 0.5)))
      table.insert(parts, ui.box({height = h, width = 6, radius = 2, fill = color}))
      tip = point.time .. " · " .. string.format("%g%%", point.value) .. (chart.native and " used" or " since first reading")
    end
    table.insert(bars, ui.column({width = 6, height = height, justify = "end", tooltip = tip}, parts))
  end
  return ui.row({gap = 9, align = "center"}, {
    ui.column({height = height, width = 40, align = "end", justify = "space_between"}, {
      label(tostring(chart.scale) .. "%", 12), label("0%", 12),
    }),
    ui.row({height = height, flexGrow = 1, gap = 0, fill = "surface", radius = 3, justify = "space_between", align = "end"}, bars),
  })
end

local function graphCard(chart, color)
  local title = {label(chart.title, 15, "on_surface", "bold")}
  if chart.caption then table.insert(title, label(chart.caption, 12)) end
  local parts = {
    ui.row({align = "center", justify = "space_between"}, {
      ui.row({gap = 12, align = "center"}, title),
      label(chart.metric or chart.message, 14, color, "bold"),
    }),
  }
  if chart.bins then
    table.insert(parts, plot(chart, color))
    table.insert(parts, ui.row({gap = 0}, {
      ui.spacer({width = 49}), label(chart.start, 12), ui.spacer({flexGrow = 1}), label(chart["end"], 12),
    }))
  end
  return ui.column({padding = 12, gap = 7, fill = "surface_container", radius = 12}, parts)
end

return function(rows, groups, selected)
  if not groups or not groups[1] then return end
  local group = groups[selected] or groups[1]
  if groups[2] then
    local buttons = {}
    for index, option in ipairs(groups) do
      table.insert(buttons, ui.button({
        text = option.label, controlSize = "sm", variant = group == option and "primary" or "outline",
        onClick = index == 1 and "onMainPool" or "onPartnerPool",
      }))
    end
    table.insert(rows, ui.row({gap = 8}, buttons))
  end
  table.insert(rows, graphCard(group.charts[1], "primary"))
  table.insert(rows, graphCard(group.charts[2], "secondary"))
  table.insert(rows, label("Hover for readings · Gaps mark missing data", 12))
end

local client = require("./client.luau")

local refresh = client.reader(function(data, demo)
  local vertical = barWidget.isVertical()
  local color = client.color(data)
  local label = data.text
  if vertical then
    label = type(data.percentage) == "number" and (tostring(data.percentage) .. "%") or "—"
  end
  local parts = {}
  if demo then
    table.insert(parts, ui.label({text = "Demo", color = "on_surface_variant", fontSize = 10}))
  end
  table.insert(parts, ui.ring({
    progress = client.fraction(data.percentage), width = 16, height = 16,
    thickness = 2.5, track = "surface_container_highest", fill = color,
  }))
  table.insert(parts, ui.label({text = label, fontSize = 12, fontWeight = "semibold", color = color}))
  barWidget.render(vertical and ui.column({gap = 3, align = "center"}, parts)
    or ui.row({gap = 6, align = "center"}, parts))
  barWidget.setTooltip((demo and "Demo · " or "") .. (data.tooltip or data.text)
    .. "\nClick for details · Right-click to refresh")
end)

function update() refresh(false) end
function onClick() noctalia.togglePanel("k-med/quotaglow:details") end
function onRightClick() refresh(true) end

noctalia.setUpdateInterval(30000)
barWidget.render(ui.label({text = "…", color = "on_surface_variant"}))
update()

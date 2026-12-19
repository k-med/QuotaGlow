local client = require("./client.luau")
local visible = false

local function label(text, size, color, weight)
  return ui.label({text = text, fontSize = size or 13, color = color or "on_surface_variant",
    fontWeight = weight or "normal", maxLines = 8, maxWidth = 360})
end

local function render(data, demo)
  if not visible then return end
  local accent = client.color(data)
  local rows = {}
  local status = {
    ok = "Quota remaining", low = "Running low", critical = "Almost empty",
    blocked = "Limit reached", stale = "Cached reading · may be out of date",
    unavailable = "Quota unavailable",
  }
  if demo then
    table.insert(rows, label("Demo mode · Sample readings", 13, "primary", "medium"))
  end
  table.insert(rows, label(status[data.class] or "Reading quota…", 16, accent, "bold"))
  for _, window in ipairs(data.windows) do
    local pct = window.remaining
    local color = pct <= 5 and "error" or pct <= 20 and "#f3c180" or "primary"
    local card = {
      ui.row({gap = 8, align = "center"}, {
        label(window.label, 15, "on_surface", "medium"), ui.spacer({flexGrow = 1}),
        label(tostring(pct) .. "% left", 15, color, "bold"),
      }),
      ui.progress({progress = client.fraction(pct), height = 6, radius = 3,
        fill = color, track = "surface_container_highest"}),
    }
    if window.reset and window.reset ~= "" then
      table.insert(card, label("Reset · " .. window.reset))
    end
    table.insert(rows, ui.column({gap = 8, padding = 14, radius = 12, fill = "surface_container"}, card))
  end
  if data.note and data.note ~= "" and (not demo or data.class == "unavailable") then
    table.insert(rows, label(data.note))
  end
  panel.render(ui.column({gap = 12, padding = 16, flexGrow = 1}, {
    ui.row({gap = 8, align = "center"}, {
      ui.glyph({name = "chart-donut", size = 22, color = accent}),
      label(data.name or "QuotaGlow", 19, "on_surface", "bold"),
      ui.spacer({flexGrow = 1}),
      ui.button({glyph = "refresh", variant = "ghost", controlSize = "sm", onClick = "onRefresh"}),
      ui.button({glyph = "x", variant = "ghost", controlSize = "sm", onClick = "onDismiss"}),
    }),
    ui.scroll({key = "quota", gap = 10, flexGrow = 1}, rows),
    ui.button({text = "Provider settings", variant = "outline", controlSize = "sm", onClick = "onSettings"}),
  }))
end

local refresh = client.reader(render)
function onOpen()
  visible = true
  render({windows = {}}, false)
  refresh(false)
end
function onClose() visible = false end
function update() if visible then refresh(false) end end
function onRefresh() refresh(true) end
function onDismiss() panel.close() end
function onSettings()
  panel.close()
  noctalia.runAsync({"noctalia", "msg", "settings-open-plugin", "k-med/quotaglow"})
end

noctalia.setUpdateInterval(30000)

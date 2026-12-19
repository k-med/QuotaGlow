local client = require("./client.luau")
local spec = {name = "Google", glyph = "brand-google"}
local styles = {"sleek", "minimal", "labeled"}
local current = nil
local busy = false
local lastConfigStyle = nil
local activeStyle = "sleek"
local lastScrollAt = 0

local function syncConfigStyle()
  local configured = noctalia.getConfig("bar_style") or "sleek"
  if configured ~= lastConfigStyle then
    lastConfigStyle = configured
    activeStyle = configured
  end
end

local function render()
  syncConfigStyle()
  barWidget.render(client.buildBarTree(spec, current, activeStyle, barWidget.isVertical()))
  if current == nil then
    barWidget.setTooltip({{"Google Antigravity", "Loading…"}, {"Actions", "Click: usage · Right: refresh · Scroll: style"}})
  else
    client.applyTooltip(current, "Click for Google Antigravity usage details")
  end
end

local function refresh(force)
  if busy then return end
  busy = true
  client.read(force, function(data)
    busy = false
    if data ~= nil then
      current = data
    elseif current == nil then
      current = {bar = {available = false, color = "#ffb86c", short_state = "—"}, tooltip = "Usage reader unavailable. Click for details; right-click to retry."}
    end
    render()
  end)
end

function update()
  syncConfigStyle()
  refresh(false)
end
function onClick() noctalia.togglePanel("k-med/google-usage:details") end
function onRightClick() refresh(true) end
function onScroll(axis, steps, startsGesture)
  local now = os.clock()
  if not startsGesture and now - lastScrollAt < 0.2 then return end
  if type(steps) == "number" and steps == 0 then return end
  lastScrollAt = now
  local dir = (type(steps) == "number" and steps < 0) and -1 or 1
  local index = 1
  for i, name in ipairs(styles) do
    if name == activeStyle then index = i break end
  end
  activeStyle = styles[((index - 1 + dir) % #styles) + 1]
  render()
end
function onIpc(event)
  if event == "refresh" then refresh(true) end
end

noctalia.setUpdateInterval(3000)
render()
update()

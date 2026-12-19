-- Test argument handling and widget rendering without running any commands.
local captured, rendered
local setting = [[sample with spaces, "quotes" and $signs]]
ui = setmetatable({}, {__index = function(_, kind)
  return function(props, children)
    return {kind = kind, props = props, children = children or {}}
  end
end})
local function find(node, kind, text)
  if node.kind == kind and (not text or node.props.text == text) then return node end
  for _, child in ipairs(node.children) do
    local hit = find(child, kind, text)
    if hit then return hit end
  end
end
local fixture = {bar = {available = true, windows = {
  {label = "7d", remaining = 43, reset = "3d"}
}, ring_fraction = 0.43}}
noctalia = {
  setUpdateInterval = function() end,
  getConfig = function(key)
    if key == "billing_date" then return setting end
  end,
  expandPath = function(value) return value end,
  runAsync = function(command, callback)
    assert(type(command) == "table")
    captured = command
    if callback then callback({exitCode = 0, stdout = "{}"}) end
    return true
  end,
  json = {decode = function() return fixture end},
}

local function chart(title)
  return {
    title = title, metric = "57% used", scale = 75, start = "09:00", ["end"] = "12:00",
    bins = {false, {time = "11:00", value = 0}, {time = "12:00", value = 57}},
  }
end

local function testPanel(provider)
  local root = "plugins/" .. provider .. "-usage/"
  local rows
  local env = setmetatable({
    require = function(name) return dofile(root .. name) end,
    panel = {
      setWantsSecondTicks = function() end,
      render = function(tree) rows = find(tree, "scroll").children end,
    },
  }, {__index = _G})
  fixture.usage_plan = {available = true, remaining = 43, name = "Weekly allowance"}
  fixture.buckets = {}
  fixture.quota_graphs = {{label = "Main", charts = {chart("5-hour window"), chart("7-day window")}}}
  if provider == "google" then
    fixture.quota_graphs[2] = {label = "Partner", charts = {chart("Partner 5h"), chart("Partner 7d")}}
  end
  assert(loadfile(root .. "panel.luau", "t", env))()
  env.onOpen()
  assert(captured[#captured] == "--graphs")
  assert(find(rows[1], "ring").props.progress == 0.43)
  assert(find(rows[1], "label", "43% left"))
  local first = provider == "google" and 3 or 2
  assert(find(rows[first], "label", "5-hour window") and find(rows[first], "box"))
  assert(find(rows[first + 1], "label", "7-day window") and find(rows[first + 1], "box"))
  assert(find(rows[#rows], "label", "Reset time"))
  if provider == "google" then
    env[find(rows[2], "button", "Partner").props.onClick]()
    assert(find(rows[first], "label", "Partner 5h") and find(rows[first + 1], "label", "Partner 7d"))
    env[find(rows[2], "button", "Main").props.onClick]()
    assert(find(rows[first], "label", "5-hour window"))
  end
  env.onClose()
end

for _, provider in ipairs({"codex", "google", "grok"}) do
  local client = dofile("plugins/" .. provider .. "-usage/client.luau")
  assert(select("#", client.number(123456)) == 1 and client.number(123456) == "123,456")
  client.read(true, function(data) rendered = data end)
  assert(captured[1] == "~/.local/share/quotaglow/bin/noctalia-" .. provider .. "-usage")
  assert(captured[4] == "--billing-date=" .. setting)
  assert(#captured == 8 and captured[8] == "--refresh")
  for _, style in ipairs({"minimal", "sleek", "labeled"}) do
    for _, vertical in ipairs({true, false}) do
      assert(client.buildBarTree({name = provider, glyph = "star"}, rendered, style, vertical))
    end
  end
  client.dashboard()
  assert(captured[1] == "xdg-open" and captured[2]:sub(1, 8) == "https://")
  testPanel(provider)
end
print("Detailed widget checks passed")

-- Test argument handling and widget rendering without running any commands.
local captured, rendered
local setting = [[sample with spaces, "quotes" and $signs]]
local function node(props, children)
  return {props = props, children = children}
end
ui = setmetatable({}, {__index = function() return node end})
noctalia = {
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
  json = {decode = function() return {bar = {available = true, windows = {
    {label = "7d", remaining = 43, reset = "3d"}
  }, ring_fraction = 0.43}} end},
}
for _, provider in ipairs({"codex", "google", "grok"}) do
  local client = dofile("plugins/" .. provider .. "-usage/client.luau")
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
end
print("Detailed widget checks passed")

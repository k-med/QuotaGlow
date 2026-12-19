-- Run from the checkout with Lua 5.2+. All host activity stays in memory.
local root = "plugins/quotaglow/"
local config, commands, callbacks = {}, {}, {}
local bar, details, tooltip, toggled, closed
local vertical, failLaunch = false, false
local function node(kind)
  return function(props, children)
    return {kind = kind, props = props, children = children or {}}
  end
end
local function contains(tree, kind, key, value)
  if tree.kind == kind and tree.props[key] == value then return true end
  for _, child in ipairs(tree.children) do
    if contains(child, kind, key, value) then return true end
  end
  return false
end
local function snapshot(provider)
  if provider == "invalid" then error("invalid JSON") end
  return {
    name = provider, provider = provider, percentage = 15, class = "low",
    text = provider .. " 15%", tooltip = provider .. " limits", note = "Sample note",
    windows = {{label = "5h", remaining = 15, reset = "1h"}, {label = "7d", remaining = 32}},
  }
end
local host = setmetatable({
  ui = setmetatable({}, {__index = function(_, kind) return node(kind) end}),
  noctalia = {
    getConfig = function(key) return config[key] end,
    expandPath = function(path) return path:gsub("^~", "/sample") end,
    setUpdateInterval = function(ms) assert(ms == 30000) end,
    togglePanel = function(id) toggled = id end,
    json = {decode = snapshot},
    runAsync = function(argv, callback)
      assert(type(argv) == "table")
      if failLaunch then return false end
      table.insert(commands, table.concat(argv, " "))
      if callback then table.insert(callbacks, callback) end
      return true
    end,
  },
  barWidget = {
    isVertical = function() return vertical end,
    render = function(tree) bar = tree end,
    setTooltip = function(text) tooltip = text end,
  },
  panel = {
    render = function(tree) details = tree end,
    close = function() closed = true end,
  },
}, {__index = _G})
local function entry(file)
  local env = setmetatable({}, {__index = host})
  env.require = function(path) return assert(loadfile(root .. path, "t", env))() end
  assert(loadfile(root .. file, "t", env))()
  return env
end
local function reply(provider)
  table.remove(callbacks, 1)({exitCode = 0, stdout = provider})
end
local function checkCommand(provider, suffix)
  local expected = "/sample/.local/bin/quotaglow show " .. provider .. " --format json" .. suffix
  assert(commands[#commands] == expected, commands[#commands])
end

local widget = entry("widget.luau")
checkCommand("codex", " --demo")
widget.update()
assert(#commands == 1)
reply("codex")
assert(contains(bar, "ring", "progress", 0.15) and tooltip:find("Demo"))
widget.onClick()
assert(toggled == "k-med/quotaglow:details")
vertical = true
for _, provider in ipairs({"codex", "google", "grok", "claude", "zai", "openrouter", "copilot", "custom"}) do
  config.provider = provider
  widget.onRightClick()
  checkCommand(provider, " --demo")
  reply(provider)
  assert(bar.kind == "column" and contains(bar, "label", "text", "15%"))
end
config.provider = "invalid;echo bad"
local count = #commands
widget.onRightClick()
assert(#commands == count and tooltip:find("valid provider"))
config.provider, config.demo = "zai", false
widget.onRightClick()
checkCommand("zai", " --refresh")
config.demo = true
widget.update()
reply("zai")
assert(not tooltip:find("zai limits"))
reply("zai")
assert(tooltip:find("Demo"))
widget.update()
reply("invalid")
assert(tooltip:find("installation"))
failLaunch = true
widget.update()
assert(tooltip:find("installation"))
failLaunch = false

local panel = entry("panel.luau")
panel.onOpen()
checkCommand("zai", " --demo")
reply("zai")
assert(contains(details, "progress", "progress", 0.32))
assert(contains(details, "label", "text", "Reset · 1h"))
config.demo = false
panel.update()
checkCommand("zai", "")
reply("zai")
assert(contains(details, "label", "text", "Sample note"))
panel.onRefresh()
checkCommand("zai", " --refresh")
panel.onClose()
details = nil
reply("zai")
assert(details == nil)
panel.onSettings()
assert(closed and commands[#commands] == "noctalia msg settings-open-plugin k-med/quotaglow")
print("QuotaGlow widget and panel checks passed")

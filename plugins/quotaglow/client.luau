local M = {}
local providers = {
  codex = "Codex", google = "Antigravity", grok = "Grok", claude = "Claude Code",
  zai = "Z.ai", openrouter = "OpenRouter", copilot = "GitHub Copilot", custom = "Custom",
}
local colors = {
  ok = "primary", low = "#f3c180", critical = "error", blocked = "error",
  stale = "#b39fcd", unavailable = "on_surface_variant",
}

function M.color(data)
  return colors[data.class] or "on_surface_variant"
end

function M.fraction(pct)
  return type(pct) == "number" and math.max(0, math.min(1, pct / 100)) or 0
end

local function settings()
  return noctalia.getConfig("provider") or "codex", noctalia.getConfig("demo") ~= false
end

-- Each entry owns its pending read. Ignore late replies after a settings change.
function M.reader(render)
  local pending, lastProvider, lastDemo
  return function(force)
    local provider, demo = settings()
    if pending and pending.provider == provider and pending.demo == demo then return end
    local request = {provider = provider, demo = demo}
    pending = request
    local name = providers[provider]
    local function finish(data, note)
      if pending ~= request then return end
      pending = nil
      local current, preview = settings()
      if current ~= provider or preview ~= demo then return end
      if not data then
        local reason = note or "Could not read quota. Check the QuotaGlow installation."
        data = {name = name or "QuotaGlow", class = "unavailable", windows = {},
          text = (name or "QuotaGlow") .. " —", tooltip = reason, note = reason}
      end
      render(data, demo)
    end
    if not name then
      finish(nil, "Choose a valid provider in the plugin settings.")
      return
    end
    if lastProvider ~= provider or lastDemo ~= demo then
      lastProvider, lastDemo = provider, demo
      render({name = name, windows = {}, text = name .. " …"}, demo)
    end
    local command = {noctalia.expandPath("~/.local/bin/quotaglow"), "show", provider, "--format", "json"}
    if demo then
      table.insert(command, "--demo")
    elseif force then
      table.insert(command, "--refresh")
    end
    local launched = noctalia.runAsync(command, function(result)
      if result.exitCode == 0 then
        local ok, data = pcall(noctalia.json.decode, result.stdout or "")
        if ok and type(data) == "table" and data.provider == provider
          and type(data.windows) == "table" and type(data.text) == "string" then
          finish(data)
          return
        end
      end
      finish(nil)
    end, 30000)
    if not launched then finish(nil) end
  end
end

return M

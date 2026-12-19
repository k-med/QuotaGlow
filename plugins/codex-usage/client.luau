local M = {}

-- Keep status severity with crisp warm amber instead of Breeze's purple tertiary.
function M.color(value, fallback)
  if value == "#ff5555" then return "error" end
  if value == "#ffb86c" then return "#fdbc4b" end
  return value or fallback or "on_surface"
end

function M.read(force, callback, graphs)
  local command = {
    noctalia.expandPath("~/.local/share/quotaglow/bin/noctalia-codex-usage"),
    "--billing-amount-aud=" .. tostring(noctalia.getConfig("billing_amount_aud") or ""),
    "--billing-amount-usd=" .. tostring(noctalia.getConfig("billing_amount_usd") or ""),
    "--billing-date=" .. tostring(noctalia.getConfig("billing_date") or ""),
    "--billing-cycle=" .. tostring(noctalia.getConfig("billing_cycle") or "monthly"),
    "--usage-target-percent=" .. tostring(noctalia.getConfig("usage_target_percent") or 100),
    "--api-credit-status=" .. tostring(noctalia.getConfig("api_credit_status") or "unknown"),
  }
  if force then table.insert(command, "--refresh") end
  if graphs then table.insert(command, "--graphs") end
  local launched = noctalia.runAsync(command, function(result)
    if result.exitCode ~= 0 then
      callback(nil)
      return
    end
    local ok, data = pcall(noctalia.json.decode, result.stdout or "")
    callback(ok and type(data) == "table" and data or nil)
  end)
  if not launched then callback(nil) end
end

function M.buildBarTree(spec, data, style, isVertical)
  local bar = type(data) == "table" and data.bar or nil
  local glyphSize = isVertical and 15 or 14

  if bar == nil then
    local parts = {
      ui.glyph({name = spec.glyph, size = glyphSize, color = "on_surface_variant"}),
      ui.ring({progress = 0, width = 15, height = 15, thickness = 2.4, fill = "primary", track = "surface_container_highest"}),
      ui.label({text = "…", fontSize = 11, color = "on_surface_variant"}),
    }
    return isVertical and ui.column({gap = 3, align = "center"}, parts) or ui.row({gap = 6, align = "center"}, parts)
  end

  local ringColor = M.color(bar.color or (data and data.color), "primary")
  local isAlert = ringColor == "error" or ringColor == "#fdbc4b"
  local glyphColor = isAlert and ringColor or "on_surface"

  if not bar.available then
    local parts = {ui.glyph({name = spec.glyph, size = glyphSize, color = "#fdbc4b"})}
    if style == "labeled" and not isVertical then
      table.insert(parts, ui.label({text = spec.name, fontSize = 11.5, fontWeight = "medium", color = "on_surface_variant"}))
    end
    table.insert(parts, ui.ring({progress = 0, width = 15, height = 15, thickness = 2.4, fill = "#fdbc4b", track = "surface_container_highest"}))
    table.insert(parts, ui.label({text = bar.short_state or "—", fontSize = 11, fontWeight = "medium", color = "#fdbc4b"}))
    return isVertical and ui.column({gap = 3, align = "center"}, parts) or ui.row({gap = 6, align = "center"}, parts)
  end

  local ringProgress = type(bar.ring_fraction) == "number" and math.max(0, math.min(1, bar.ring_fraction)) or 0
  local ringTrack = (bar.blocked or ringProgress <= 0) and "#5a242b" or "surface_container_highest"
  local windows = type(bar.windows) == "table" and bar.windows or {}
  local tightest = windows[1]
  for _, w in ipairs(windows) do
    if tightest == nil or (w.remaining or 100) < (tightest.remaining or 100) then
      tightest = w
    end
  end

  if isVertical then
    local pctText = tightest and (tostring(tightest.remaining) .. "%") or "—"
    return ui.column({gap = 3, align = "center"}, {
      ui.glyph({name = spec.glyph, size = glyphSize, color = glyphColor}),
      ui.ring({progress = ringProgress, width = 16, height = 16, thickness = 2.4, fill = ringColor, track = ringTrack}),
      ui.label({text = pctText, fontSize = 10.5, fontWeight = "semibold", color = isAlert and ringColor or "on_surface"}),
    })
  end

  local parts = {ui.glyph({name = spec.glyph, size = glyphSize, color = glyphColor})}
  if style == "labeled" then
    table.insert(parts, ui.label({text = spec.name, fontSize = 11.5, fontWeight = "medium", color = "on_surface_variant"}))
  end
  table.insert(parts, ui.ring({progress = ringProgress, width = 15, height = 15, thickness = 2.4, fill = ringColor, track = ringTrack}))

  if style == "minimal" or #windows == 0 then
    local pctText = tightest and (tostring(tightest.remaining) .. "%" .. (bar.stale and "~" or "")) or "—"
    table.insert(parts, ui.label({text = pctText, fontSize = 12, fontWeight = "semibold", color = isAlert and ringColor or "on_surface"}))
  else
    for idx, w in ipairs(windows) do
      if idx > 1 then
        table.insert(parts, ui.label({text = "·", fontSize = 11, color = "outline_variant"}))
      end
      local wColor = M.color(w.color, "primary")
      local pctColor = (wColor == "error" or wColor == "#fdbc4b") and wColor or (bar.stale and "#fdbc4b" or "on_surface")
      local suffix = (bar.stale and idx == #windows) and "~" or ""
      local pairNodes = {
        ui.label({text = tostring(w.remaining) .. "%" .. suffix, fontSize = 12, fontWeight = "semibold", color = pctColor}),
      }
      if type(w.reset) == "string" and w.reset ~= "" then
        table.insert(pairNodes, ui.label({text = w.reset, fontSize = 10.5, fontWeight = "normal", color = "on_surface_variant"}))
      end
      table.insert(parts, ui.row({gap = 3, align = "center"}, pairNodes))
    end
  end

  return ui.row({gap = 6, align = "center"}, parts)
end

function M.applyTooltip(data, fallback)
  if type(data) == "table" and type(data.tooltip_rows) == "table" and #data.tooltip_rows > 0 then
    barWidget.setTooltip(data.tooltip_rows)
  elseif type(data) == "table" and type(data.tooltip) == "string" then
    barWidget.setTooltip(data.tooltip)
  else
    barWidget.setTooltip(fallback)
  end
end

function M.number(value)
  if type(value) ~= "number" then return "Not reported" end
  local digits = string.format("%.0f", value)
  local grouped = digits:reverse():gsub("(%d%d%d)", "%1,"):reverse()
  return (grouped:gsub("^,", ""))
end

function M.duration(value)
  if type(value) ~= "number" then return "Not reported" end
  local seconds = math.max(0, math.floor(value))
  local hours = math.floor(seconds / 3600)
  local minutes = math.floor((seconds % 3600) / 60)
  if hours > 0 then return string.format("%dh %dm %ds", hours, minutes, seconds % 60) end
  if minutes > 0 then return string.format("%dm %ds", minutes, seconds % 60) end
  return string.format("%ds", seconds)
end

function M.openUrl(url)
  if type(url) == "string" and url:sub(1, 8) == "https://" then
    noctalia.runAsync({"xdg-open", url})
  end
end

function M.dashboard()
  M.openUrl("https://chatgpt.com/codex/settings/usage")
end

return M

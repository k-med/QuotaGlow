local client = require("./client.luau")
local benefits = require("./benefits.luau")
local drawGraphs = require("./graphs.luau")
local selectedPool = 1
local current = nil
local busy = false
local visible = false
local lastFetch = 0
local activeTab = "usage"
local links = {}

local function text(value, size, color, weight)
  return ui.label({text = tostring(value), fontSize = size or 14, color = client.color(color), fontWeight = weight or "normal", maxLines = 4})
end

local function pair(name, value, color)
  return ui.row({gap = 10, align = "center", justify = "space_between"}, {
    text(name, 14, "on_surface_variant"),
    ui.label({text = tostring(value), fontSize = 14, fontWeight = "medium", color = client.color(color), maxWidth = 300, maxLines = 3}),
  })
end

local function card(children)
  return ui.column({gap = 8, padding = 14, fill = "surface_container", radius = 12}, children)
end

local function heading(value)
  return text(value, 14, "primary", "bold")
end

local function button(label, callback)
  return ui.button({text = label, variant = "outline", controlSize = "sm", onClick = callback})
end

local function note(value)
  return ui.label({text = value, fontSize = 13, color = "on_surface_variant", maxWidth = 480, maxLines = 4})
end

local function billingCard(rows, data)
  local bill = data.billing
  if not bill then return end
  local parts = {heading("Saved billing schedule")}
  if bill.warning then table.insert(parts, text(bill.warning, 13, "#fdbc4b")) end
  if bill.cost ~= "Not set" then table.insert(parts, pair("Cost (AUD)", bill.cost)) end
  if bill.original_cost and bill.original_cost ~= "" then table.insert(parts, pair("Saved price", bill.original_cost)) end
  if bill.next_payment ~= "Not set" then
    local suffix = bill.countdown and bill.countdown ~= "" and " · " .. bill.countdown or ""
    table.insert(parts, pair("Next payment", bill.next_payment .. suffix, bill.color))
  end
  if bill.exchange_rate_note and bill.exchange_rate_note ~= "" then table.insert(parts, note(bill.exchange_rate_note)) end
  if bill.note then table.insert(parts, note(bill.note)) end
  table.insert(rows, card(parts))
end

local function planTab(rows, data)
  local info = benefits(data)
  local sources = {settings = "Selected in Settings", account = "Account tier", inferred = "Estimated", snapshot = "Saved snapshot"}
  local origin = sources[data.plan_source] or "Unconfirmed"
  if data.plan_source == "account" and (data.stale or data.auth_required) then origin = "Last reported" end
  table.insert(rows, ui.row({gap = 8, align = "center", justify = "space_between"}, {
    text(info.title, 18, "on_surface", "bold"), text(origin, 13, "on_surface_variant"),
  }))
  if info.note then table.insert(rows, note(info.note)) end
  for _, section in ipairs(info.sections) do
    local parts = {heading(section.title)}
    for _, row in ipairs(section.rows) do
      table.insert(parts, pair(row[1], row[2]))
    end
    if section.note then table.insert(parts, note(section.note)) end
    table.insert(rows, card(parts))
  end
  links = info.links
  table.insert(rows, note("Official sources"))
  for start = 1, #links, 3 do
    local buttons = {}
    for i = start, math.min(start + 2, #links) do
      table.insert(buttons, button(links[i][1], "onSource" .. tostring(i)))
    end
    table.insert(rows, ui.row({gap = 8}, buttons))
  end
end

local function usageTab(rows, data)
  local plan = data.usage_plan or {}
  if not current then
    table.insert(rows, note("Reading usage…"))
  elseif not plan.available then
    table.insert(rows, card({heading("Waiting for usage"), text("Run grok login in a terminal and refresh.")}))
  else
    local old = data.stale or data.auth_required or plan.status == "stale" or plan.status == "reset_due"
    local color = old and "#fdbc4b" or client.color(plan.color, "primary")
    local fraction = math.max(0, math.min(1, plan.remaining / 100))
    table.insert(rows, card({
      ui.row({gap = 14, align = "center"}, {
        ui.ring({progress = fraction, width = 54, height = 54, thickness = 5, fill = color, track = "surface_container_highest"}),
        ui.column({gap = 3, flexGrow = 1}, {
          text(string.format("%g%% left", plan.remaining), 25, color, "bold"),
          note((old and "Last reported · " or "") .. plan.name),
        }),
        text(plan.status == "reset_due" and "Reset due" or plan.time_left and ("Resets in " .. plan.time_left) or "", 15, "on_surface", "medium"),
      }),
    }))
    drawGraphs(rows, data.quota_graphs, selectedPool)
    local parts = {pair("Reset time", plan.reset_time or "Unknown")}
    if plan.status == "ready" and not old then
      local unit = plan.pace_unit == "points/hour" and "hour" or "day"
      local amount = plan.pace_amount < 0.05 and "<0.1" or string.format("%.1f", plan.pace_amount)
      table.insert(parts, pair(string.format("Pace to %g%% used", plan.target), amount .. "% of total per " .. unit, "primary"))
    else
      table.insert(parts, text(plan.message or "Refresh for current usage.", 13, plan.status == "blocked" and "error" or "on_surface_variant"))
    end
    table.insert(rows, card(parts))
  end

  for _, bucket in ipairs(data.buckets or {}) do
    local parts = {heading(bucket.title or bucket.id)}
    if #(bucket.windows or {}) == 0 then table.insert(parts, note("No percentage reported")) end
    for i, window in ipairs(bucket.windows or {}) do
      if bucket.id ~= plan.bucket_id or i ~= plan.window_index then
        table.insert(parts, pair(window.label .. " window", string.format("%g%% left", window.remaining), window.color))
        table.insert(parts, ui.progress({progress = window.remaining_fraction, fill = client.color(window.color, "primary"), track = "surface_container_highest", height = 6, radius = 3}))
        local reset = window.reset_at and " · " .. window.reset_time or ""
        table.insert(parts, note(window.countdown .. reset))
      end
    end
    if bucket.disabled then table.insert(parts, text("This pool is disabled", 13, "error", "bold")) end
    if #parts > 1 then table.insert(rows, card(parts)) end
  end
  if #(data.product_usage or {}) > 0 then
    local breakdown = {heading("Usage by product")}
    for _, item in ipairs(data.product_usage) do
      table.insert(breakdown, pair(item.product, string.format("%g%% used", item.used)))
    end
    table.insert(rows, card(breakdown))
  end
end

local function creditsTab(rows, data)
  local credits = data.credits_overview or {}
  local balance = {
    heading("Prepaid and extra usage"),
    pair("Prepaid balance", credits.prepaid_balance or "Not reported"),
    pair("On-demand overages", data.available and credits.on_demand_label or "Unknown", credits.on_demand_enabled and "primary" or "on_surface_variant"),
  }
  if credits.on_demand_cap ~= nil and credits.on_demand_cap ~= "" then
    table.insert(balance, pair("On-demand cap", (credits.on_demand_used ~= "" and credits.on_demand_used or "US$0.00") .. " / " .. credits.on_demand_cap))
  end
  if credits.included_used ~= nil and credits.included_used ~= "" and credits.monthly_limit ~= nil and credits.monthly_limit ~= "" then
    table.insert(balance, pair("Included spend", credits.included_used .. " / " .. credits.monthly_limit))
  end
  table.insert(balance, pair("Auto top-up", credits.auto_topup_label or "Not reported"))
  if credits.auto_topup_detail ~= nil and credits.auto_topup_detail ~= "" then
    table.insert(balance, text(credits.auto_topup_detail, 12, "on_surface_variant"))
  end
  if data.available then table.insert(balance, pair("Billing mode", credits.billing_mode or "Not reported")) end
  table.insert(rows, card(balance))
  local history = data.history or {}
  if #history > 0 then
    local histParts = {heading("Recent billing cycles")}
    for index = #history, 1, -1 do
      local entry = history[index]
      local detail = "Included " .. client.usdCents(entry.included_cents)
      if type(entry.on_demand_cents) == "number" and entry.on_demand_cents > 0 then
        detail = detail .. " · On-demand " .. client.usdCents(entry.on_demand_cents)
      end
      table.insert(histParts, pair(entry.label, detail))
    end
    table.insert(rows, card(histParts))
  end
  billingCard(rows, data)
end

local function activityTab(rows, data)
  local info = {
    heading("Data source"),
    pair("Source", data.source or "Waiting for account data"),
    pair("Updated", data.updated_at or "Not yet"),
  }
  local credits = data.credits_overview or {}
  if data.active_model and data.active_model ~= "" then table.insert(info, pair("Active model", data.active_model)) end
  if credits.cli_version and credits.cli_version ~= "" then table.insert(info, pair("Grok CLI version", credits.cli_version)) end
  for _, bucket in ipairs(data.buckets or {}) do
    if bucket.model and bucket.model ~= "" then
      table.insert(info, note((bucket.title or bucket.id) .. " · " .. bucket.model))
    end
  end
  table.insert(rows, card(info))

  local tokens = data.tokens or {}
  local activity = {
    heading("Local CLI token activity"),
    pair("Total local tokens", client.number(tokens.lifetimeTokens)),
    pair("Cache read tokens", client.number(tokens.cacheReadTokens)),
    pair("Reasoning tokens", client.number(tokens.reasoningTokens)),
    pair("Peak daily tokens", client.number(tokens.peakDailyTokens)),
    pair("Current streak (days)", client.number(tokens.currentStreakDays)),
    pair("Longest streak (days)", client.number(tokens.longestStreakDays)),
  }
  local daily = data.daily or {}
  if #daily > 0 then
    table.sort(daily, function(a, b) return a.date < b.date end)
    local points, peak = {}, 1
    for index = math.max(1, #daily - 13), #daily do peak = math.max(peak, daily[index].tokens or 0) end
    for index = math.max(1, #daily - 13), #daily do table.insert(points, (daily[index].tokens or 0) / peak) end
    if #points == 1 then table.insert(points, points[1]) end
    table.insert(activity, note(#daily == 1 and "Latest reported day" or "Last " .. tostring(math.min(14, #daily)) .. " reported days"))
    table.insert(activity, ui.graph({values = points, color = "primary", lineWidth = 2, fillOpacity = 0.15, height = 70}))
    table.insert(activity, pair(daily[#daily].date, client.number(daily[#daily].tokens) .. " tokens"))
  end
  table.insert(activity, text("These totals cover local Grok CLI sessions only.", 12, "on_surface_variant"))
  if #daily > 0 or next(tokens) ~= nil then
    table.insert(rows, card(activity))
  else
    table.insert(rows, card({heading("Local token activity"), note("No local totals. To opt in, start Noctalia with QUOTAGLOW_LOCAL_STATS=1 and refresh.")}))
  end
end

local tabs = {
  {"usage", "Usage", "onUsageTab", usageTab},
  {"plan", "Plan", "onPlanTab", planTab},
  {"credits", "Credits", "onCreditsTab", creditsTab},
  {"activity", "Activity", "onActivityTab", activityTab},
}

local function render()
  local data = current or {}
  local rows, buttons = {}, {}
  for _, tab in ipairs(tabs) do
    local selected = activeTab == tab[1]
    table.insert(buttons, ui.button({text = tab[2], variant = selected and "primary" or "outline", controlSize = "sm", onClick = tab[3]}))
    if selected then tab[4](rows, data) end
  end
  local title = data.plan_label or "Reading account…"
  if data.plan_source == "settings" then title = title .. " (selected)" end
  if data.plan_source == "inferred" then title = "Estimated tier · " .. title end
  local status = data.status_message or "Waiting for usage"
  panel.render(ui.column({gap = 10, padding = 16, flexGrow = 1}, {
    ui.row({gap = 10, align = "center"}, {
      ui.glyph({name = "brand-x", size = 24, color = "primary"}),
      text("Grok", 20, "on_surface", "bold"),
      ui.spacer({flexGrow = 1}),
      ui.button({glyph = "refresh", variant = "ghost", controlSize = "sm", enabled = not data.refreshing, onClick = "onRefresh"}),
      ui.button({glyph = "x", variant = "ghost", controlSize = "sm", onClick = "onCloseClicked"}),
    }),
    ui.row({gap = 8}, buttons),
    text(activeTab == "plan" and "Plan guide · terms vary by region and may change" or title .. " · " .. status, 13,
      activeTab ~= "plan" and (data.stale or data.auth_required) and "#fdbc4b" or "on_surface_variant"),
    ui.scroll({key = activeTab, gap = 10, flexGrow = 1}, rows),
    ui.row({gap = 8}, {button("Usage dashboard", "onDashboard"), button("Settings", "onBillingSettings")}),
  }))
end

local function fetch(force)
  if busy then return end
  busy = true
  lastFetch = os.time()
  client.read(force, function(data)
    busy = false
    if data ~= nil then
      current = data
    else
      current = current or {}
      current.stale = true
      current.refreshing = false
      current.status_message = "Usage reader unavailable"
      if current.usage_plan ~= nil then
        current.usage_plan.status = "stale"
        current.usage_plan.message = "Refresh to get a current usage plan."
      end
    end
    if visible then render() end
  end, true)
end

function onOpen()
  selectedPool = 1
  visible = true
  activeTab = "usage"
  render()
  fetch(false)
end
function onClose() visible = false end
function update() if visible and os.time() - lastFetch >= 3 then fetch(false) end end
function onRefresh() fetch(true) end
function onDashboard() client.dashboard() end
function onMainPool() selectedPool = 1 render() end
function onPartnerPool() selectedPool = 2 render() end
function onUsageTab() activeTab = "usage" render() end
function onPlanTab() activeTab = "plan" render() end
function onCreditsTab() activeTab = "credits" render() end
function onActivityTab() activeTab = "activity" render() end

local function openSource(index)
  if activeTab == "plan" and links[index] then client.openUrl(links[index][2]) end
end
function onSource1() openSource(1) end
function onSource2() openSource(2) end
function onSource3() openSource(3) end

function onBillingSettings()
  panel.close()
  noctalia.runAsync("noctalia msg settings-open-plugin k-med/grok-usage")
end
function onCloseClicked() panel.close() end

noctalia.setUpdateInterval(3000)
panel.setWantsSecondTicks(true)

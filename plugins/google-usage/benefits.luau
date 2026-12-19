-- Personal plans. Keep the published allowances independent
-- of Antigravity's current usage and any extra AI credits on the account.
local links = {
  {"Google One", "https://one.google.com/about/google-ai-plans/"},
  {"Gemini limits", "https://support.google.com/gemini/answer/16275805?hl=en"},
  {"Antigravity", "https://antigravity.google/docs/plans/"},
}

-- Additional references for notebook sizes, monthly credits and activation:
-- https://support.google.com/gemininotebook/answer/16213268
-- https://support.google.com/flow/answer/16526234
-- https://developers.google.com/profile/help/benefits
local plans = {
  free = {
    name = "Free", limit = "Standard", context = "32K", storage = "15 GB",
    books = "100", sources = "50", notes = "500",
  },
  ai_plus = {
    name = "Plus", limit = "2× Free", context = "128K", storage = "400 GB or 2 TB",
    books = "200", sources = "100", notes = "500",
    flow = "200", music = "3,000", colab = "50",
  },
  ai_pro = {
    name = "Pro", limit = "4× Free", context = "1M", storage = "5 TB",
    books = "500", sources = "300", notes = "500",
    flow = "1,000", music = "10,000", colab = "200", cloud = "US$10",
    youtube = "Lite individual", home = "Standard",
  },
  ai_ultra_5x = {
    name = "Ultra 5×", limit = "5× Pro", context = "1M", storage = "20 TB",
    books = "500", sources = "500", notes = "600",
    flow = "10,000", music = "30,000", colab = "1,000", cloud = "US$40",
    youtube = "Premium Family", home = "Advanced",
  },
  ai_ultra_20x = {
    name = "Ultra 20×", limit = "20× Pro", context = "1M", storage = "30 TB",
    books = "500", sources = "600", notes = "600",
    flow = "25,000", music = "30,000", colab = "2,000", cloud = "US$100",
    youtube = "Premium Family", home = "Advanced",
  },
}

local function otherPlan(code)
  if code == "enterprise" then
    return {
      title = "Gemini Enterprise",
      note = "Your organisation controls model access and individual caps.",
      sections = {{
        title = "Antigravity and Gemini",
        rows = {
          {"Standard or Plus", "7-day pool across seats"},
          {"Included models", "Google Gemini"},
          {"Overages", "Optional usage billing"},
          {"Pay as you go", "Per token, no included pool"},
        },
      }},
      links = {{"Enterprise plans", "https://antigravity.google/docs/enterprise/"}},
    }
  elseif code == "payg" then
    return {
      title = "Gemini API",
      note = "The API uses project limits. Check Google One separately for any personal subscription.",
      sections = {{
        title = "Antigravity with an API key",
        rows = {
          {"Local model calls", "Gemini Developer API rates"},
          {"Rate limits", "By model and project tier"},
          {"Cloud conversations", "Use the Antigravity plan"},
        },
      }},
      links = {
        {"API rates", "https://ai.google.dev/gemini-api/docs/pricing"},
        {"Rate limits", "https://ai.google.dev/gemini-api/docs/rate-limits"},
        links[3],
      },
    }
  end
  return {
    title = "Google AI · Tier unknown",
    note = "Select your Google AI plan in Settings to see its allowances.",
    sections = {{
      title = "How to check your plan",
      rows = {{"Subscription", "Google One membership"}, {"Model limits", "Antigravity → Settings → Models"}},
    }},
    links = links,
  }
end

return function(data)
  local aliases = {pro = "ai_pro", ultra = "ai_ultra", plus = "ai_plus"}
  local code = aliases[data.plan] or data.plan
  local tiers = {plans[code]}
  if code == "pro_or_ultra" then
    tiers = {plans.ai_pro, plans.ai_ultra_5x, plans.ai_ultra_20x}
  elseif code == "ai_ultra" then
    tiers = {plans.ai_ultra_5x, plans.ai_ultra_20x}
  elseif not plans[code] then
    return otherPlan(code)
  end

  local compare = #tiers > 1
  local function values(key)
    if not compare then return tiers[1][key] end
    local parts = {}
    for _, tier in ipairs(tiers) do table.insert(parts, tier[key]) end
    return parts
  end
  local paid = code ~= "free"
  local advanced = paid and code ~= "ai_plus"
  local sections = {}
  local function add(title, rows, note)
    table.insert(sections, {title = title, rows = rows, note = note})
  end

  -- https://support.google.com/gemini/answer/15274899?hl=en
  -- https://support.google.com/gemini/answer/18961634?hl=en
  add("Voice and calls", {
    {"Gemini Live", "Voice, camera and screen sharing"},
    {"Voice hours / day", "No fixed figure published"},
    {"Business calls", "Daily cap, count unpublished"},
  }, "Call availability varies by region and language.")

  if compare then
    add("Plan comparison", {
      {"Gemini app limit", values("limit")},
      {"Cloud storage", values("storage")},
      {"Sources per notebook", values("sources")},
      {"Notes per notebook", values("notes")},
    })
    sections[#sections].columns = values("name")
  end

  add("Antigravity", {
    {"Agent quota", advanced and "5-hour resets with a weekly cap" or "Weekly reset"},
    {"Models", advanced and "Gemini and partner models" or "Gemini Helium and Hydrogen"},
    {"Tab completions", "Unlimited"},
    {"Tools", "CLI and scheduled tasks"},
    {"Extra usage", advanced and "Optional AI credit overages" or "Wait for reset or upgrade"},
  }, advanced and "Agent usage varies by task. Trials may have lower limits and fewer models." or nil)

  -- https://support.google.com/gemini/answer/16316416
  add("Gemini app", {
    {"Refresh", "Every 5 hours up to a weekly cap"},
    {"Context", tiers[1].context .. " tokens"},
    {"Tools", "Deep Research, Canvas and Skills"},
    {"Media creation", paid and "Images, video and music" or "Images and music"},
    {"Schedules", paid and "Up to 10 active" or "Requires a subscription"},
  }, "Long chats, research and video use more compute. Check Gemini → Settings → Usage limits for this separate quota.")

  if not compare then table.insert(sections[#sections].rows, 1, {"Usage limit", values("limit")}) end

  if paid then
    local monthly = {
      {"Flow credits", values("flow")},
      {"Flow Music credits", values("music")},
      {"Colab compute units", values("colab")},
    }
    if advanced then table.insert(monthly, {"Cloud credits", values("cloud")}) end
    add("Monthly extras", monthly,
      "Flow also grants 50 credits daily. Monthly Flow credits expire and cannot fund Antigravity.")
    if compare then sections[#sections].columns = values("name") end
  end

  -- https://support.google.com/gemini/answer/14903178
  add("Gemini attachments", {
    {"Files per prompt", "Up to 10 · 100 MB each except video"},
    {"Video files", advanced and "2 GB each · 1 hour total" or "2 GB each · 5 min total"},
    {"Audio files", advanced and "3 hours total" or "10 min total"},
    {"Code per chat", "1 repo · 5,000 files · 100 MB"},
  })

  local perks = {}
  if compare then
    table.insert(perks, {"Gemini Notebook", tiers[1].books .. " notebooks per user"})
  else
    add("Gemini Notebook", {
      {"Notebooks", tiers[1].books .. " per user"},
      {"Sources per notebook", values("sources")},
      {"Notes per notebook", values("notes")},
    })
    table.insert(perks, {"Cloud storage", values("storage")})
  end
  if advanced then
    table.insert(perks, {"YouTube", code == "pro_or_ultra" and "Lite on Pro · Premium Family on Ultra" or tiers[1].youtube})
    table.insert(perks, {"Home Premium", code == "pro_or_ultra" and "Standard on Pro · Advanced on Ultra" or tiers[1].home})
    table.insert(perks, {"Health Premium", "Eligible devices"})
    table.insert(perks, {"Gemini integration", "Gmail, Docs, Sheets, Slides and Meet"})
    table.insert(perks, {"Coding", "AI Studio and Android Studio"})
    if code ~= "ai_pro" then table.insert(perks, {"Project Genie", "Ultra only"}) end
  elseif paid then
    table.insert(perks, {"Gemini integration", "Gmail"})
  end
  if paid then table.insert(perks, {"Family sharing", "Up to 5 others on eligible benefits"}) end
  add("Google One", perks,
    advanced and "Some benefits need activation. Claim Cloud credits in the Google Developer Program." or nil)

  return {
    title = compare and (code == "pro_or_ultra" and "Google AI Pro or Ultra" or "Google AI Ultra")
      or "Google AI " .. tiers[1].name,
    note = compare and "The exact tier is unclear. Compare the options below or select a tier in Settings." or nil,
    sections = sections,
    links = links,
  }
end

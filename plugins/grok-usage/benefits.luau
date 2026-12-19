local faq = {"Grok FAQ", "https://docs.grok.com/grok/faq"}
local plans = {"Plan comparison", "https://grok.com/pricing"}
local limits = {"Usage limits", "https://docs.grok.com/x-subscription/usage-limits"}
local bot = {"Bot usage", "https://docs.grok.com/grok-bot/faq"}

-- The original widget's "super" setting selects SuperGrok. X Super has its own code.
local legacy = {
  super = "SuperGrok", supergrok = "SuperGrok", super_grok = "SuperGrok",
  supergrok_plus = "SuperGrok Plus", supergrok_heavy = "SuperGrok Heavy", heavy = "SuperGrok Heavy",
}
local xPlans = {
  plus = "Plus", x_plus = "Plus", premium = "Premium", x_premium = "Premium",
  x_super = "Super", ultra = "Ultra", x_ultra = "Ultra", grok_ultra = "Ultra",
}
local poolSizes = {Plus = "Base", Premium = "4× Plus", Super = "15× Plus", Ultra = "50× Plus"}

local voice = {
  title = "Voice calls",
  rows = {
    {"Hours per day", "No separate daily allowance"},
    {"What counts", "Audio time, including silence"},
  },
  note = "Calls draw from the shared weekly pool. End the call when you’re done to stop using time.",
}

local function superGrok(name)
  return {
    title = name,
    note = "This is a legacy Grok subscription. The newer X plans have different limits.",
    sections = {
      voice,
      {
        title = "One weekly allowance",
        rows = {
          {"Chat", "Grok 4.7 · Fast and Expert modes"},
          {"Grok Build", "Coding with Grok models"},
          {"Images and video", "Generate and edit in chat"},
          {"Video resolution", "480p after the 720p cap"},
        },
        note = "Long coding tasks and high-quality videos use more than short chats. There’s no fixed conversion to messages.",
      },
      {
        title = "Files and media",
        rows = {
          {"Most files", "Up to 150 MB each"},
          {"Files per upload", "About 100 on web · 20 on Android"},
          {"Video references", "Up to 7 images on web"},
        },
      },
      {
        title = "Grok Bot",
        rows = {
          {"Access", name == "SuperGrok" and "Link your Grok account to Grok Build" or "Web access and account linking"},
          {"Weekly allowance", "Tracked separately in Grok Bot"},
        },
        note = "Linking is permanent. If you also have a Build plan, Bot uses the larger of the two allowances.",
      },
      {
        title = "When the weekly pool runs out",
        rows = {
          {"Chat and voice", "Free limits still apply"},
          {"Paid features", "Wait for reset or use extra credits"},
          {"Top-up expiry", "Usually 1 year from purchase"},
        },
      },
    },
    links = {faq, bot, {"Legacy plans", "https://docs.grok.com/x-subscription/pricing"}},
  }
end

local function xSubscription(tier)
  local basic = tier == "Plus"
  local build = {
    {"Included models", "Grok 4.5–4.7 and Composer 2.5"},
    {"Coding agent", basic and "Medium effort · Fast off" or "Agent, hosting and code review"},
    {"Cloud agents", basic and "Excluded" or "Included, with automations"},
    {"Third-party models", basic and "Unavailable" or "Prepaid from the first request"},
  }
  if basic then
    table.insert(build, {"Grok 4.7 context", "256K tokens"})
  elseif tier == "Super" or tier == "Ultra" then
    table.insert(build, {"Priority", tier == "Ultra" and "Peak hours and earliest model access" or "Peak hours"})
  end
  return {
    title = "X " .. tier,
    note = "These benefits apply to The X Subscription. Older standalone plans have different limits.",
    sections = {
      voice,
      {
        title = "Weekly pool",
        rows = {
          {"Included usage", poolSizes[tier]},
          {"Grok", "Chat and images"},
          {"Build", "Coding with included models"},
          {"Video and Grok Bot", basic and "Excluded" or "Included"},
        },
        note = "Grok and Build share one allowance. After it runs out, additional requests draw on prepaid credits.",
      },
      {title = "Grok Build", rows = build},
      {
        title = "Other features",
        rows = {
          {"Grok API", "Access included"},
          {"X benefits", "Link a personal X account"},
        },
      },
    },
    links = {plans, {"Build models", "https://docs.grok.com/build/agents-window/models-and-pricing"}, faq},
  }
end

return function(data)
  local code = data.plan
  if legacy[code] then return superGrok(legacy[code]) end
  if xPlans[code] then return xSubscription(xPlans[code]) end

  local title, rows, note = data.plan_label or "Grok", {}, nil
  if code == "free" then
    title = "Grok Free"
    rows = {
      {"Chat and images", "Limited"},
      {"Voice", "Free limit · hours unpublished"},
      {"Grok Build", "Limited agent requests"},
      {"Video, Bot and API", "Excluded"},
    }
  elseif code == "team" or code == "teams" then
    rows = {
      {"X team seats", "Premium, Super or Ultra"},
      {"Weekly allowance", "Per seat, based on its tier"},
      {"Prepaid credits", "Shared across the workspace"},
    }
    note = "See your workspace for the assigned seat and spending controls. Older team plans may differ."
  elseif code == "enterprise" or code == "business" then
    rows = {{"Access and limits", "Set by your organisation"}}
    note = "Your assigned licence and workspace policy determine the available models, tools and usage limits."
  elseif code == "api" or code == "payg" then
    rows = {{"API usage", "Metered by model and request"}}
    note = "Check the developer console for your rate limits and credits."
  elseif code == "premium_plus" or code == "x_premium_plus" then
    rows = {{"Grok Bot", "Available by linking your account"}}
    note = "Check X for your legacy Premium+ limits. Linked Bot usage has a separate weekly allowance."
    return {title = "X Premium+", sections = {{title = "Legacy plan", rows = rows, note = note}}, links = {bot, faq}}
  else
    title = "Grok plan unconfirmed"
    note = "Check your subscription in Grok or select your tier in the widget settings to see its benefits."
  end
  return {title = title, sections = {{title = "Access and limits", rows = rows, note = note}}, links = {plans, limits, faq}}
end

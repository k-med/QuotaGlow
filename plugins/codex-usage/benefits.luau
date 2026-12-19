-- Plan terms are separate from balances and user-entered renewal costs.
local help = "https://help.openai.com/en/articles/"
local voice = {"Voice", help .. "20001274-chatgpt-voice"}
local plans = {"Pro tiers", help .. "9793128-about-chatgpt-pro-tiers"}
local rates = {"Usage rates", help .. "12642688-chatgpt-rate-card-for-plus-pro-and-business"}
local files = {"Uploads", help .. "8555545-uploading-files-audio-and-videos-to-chatgpt"}
local pricing = {"All plans", "https://chatgpt.com/pricing/"}
local library = {"Library", help .. "20001052-using-library-to-manage-files-in-chatgpt"}
local projects = {"Projects", help .. "10169521-projects-in-chatgpt"}

local function personal(data, pro)
  local sections = {
    {
      title = "Live voice calls",
      rows = {
        {"Voice model", "Live 1.2 · expanded access"},
        {"Hours per day", "No fixed daily hours published"},
        {"Concurrent calls", "1 at a time"},
        {"Camera and screen", "iOS and Android · separate limits"},
      },
      note = pro and "Calls and tasks started by voice use the weekly pool. The remaining percentage can’t predict talk time."
        or "Voice is moving to shared usage on Plus. Check the in-app notice if your account still has a separate limit.",
    },
    {
      title = "ChatGPT and Codex",
      rows = {
        {"Shared allowance", pro and "Weekly only · no 5-hour cap" or "5-hour and weekly limits"},
        {"Instant text", "Unlimited under abuse safeguards"},
        {"Uses the pool", "Reasoning, agents, images and Codex"},
        {"Tools", "Deep research, web, files and memory"},
        {"After the limit", "Instant text or eligible paid credits"},
      },
      note = "Instant text stays outside the pool. If ChatGPT switches to higher reasoning, the task uses your allowance.",
    },
  }
  if pro and data.plan_price then table.insert(sections[2].rows, 1, {"Monthly list price", data.plan_price}) end
  local speeds = {{"Standard and Fast", "On supported models"}}
  if data.plan == "pro" or data.plan == "promax" then
    table.insert(speeds, {"Ultrafast", "GPT-6.2 Sol Work · 6× Standard"})
    if data.plan == "promax" then
      table.insert(speeds, {"Also at 6×", "GPT-6.2 Astra where available"})
      table.insert(speeds, {"Also at 8×", "GPT-6.1 Sol and GPT-6 Astra"})
    end
  else
    table.insert(speeds, {"Ultrafast", "Unavailable on this tier"})
  end
  table.insert(sections, {
    title = "Model speeds", rows = speeds,
    note = "Faster speeds draw more of your allowance than Standard. Purchased credits have their own rates.",
  })
  table.insert(sections, {
    title = "Files and projects",
    rows = {
      {"Library storage", pro and "Up to 100 GB" or "Up to 20 GB"},
      {"Files per project", pro and "40" or "25"},
      {"Project collaborators", pro and "Up to 100" or "Up to 10"},
      {"Upload rate", "Up to 80 files per 3 hours"},
      {"Per file", "512 MB · 2M tokens for text documents"},
      {"Images / sheets", "20 MB / about 50 MB each"},
      {"Custom GPT", "Up to 20 knowledge files"},
    },
    note = "Upload rates may drop during peak hours.",
  })
  if pro then
    table.insert(sections, {
      title = "API credits for eligible accounts",
      rows = {
        {"Full monthly grant", (data.credits_overview or {}).api_grant or "Check eligibility"},
        {"First grant", "Prorated after activation"},
        {"Expiry", "End of the billing cycle"},
      },
      note = "Activate in ChatGPT Billing. This funds a linked API organisation. See Credits for your saved activation status.",
    })
  end
  return {
    title = "ChatGPT " .. data.plan_label,
    sections = sections,
    links = {pro and plans or pricing, voice, rates, files, projects, library},
  }
end

return function(data)
  local code = data.plan
  if code == "prolite" or code == "pro" or code == "promax" then return personal(data, true) end
  if code == "plus" then return personal(data, false) end
  if code == "free" or code == "go" then
    local free = code == "free"
    return {
      title = free and "ChatGPT Free" or "ChatGPT Go",
      sections = {{
        title = "Voice and files",
        rows = {
          {"Voice", "Live 1.2 Quip · audio only"},
          {"Voice time", free and "Limited · hours may change" or "3 hours per rolling 24 hours"},
          {"Library storage", free and "Up to 512 MB" or "Up to 4 GB"},
          {"Files per project", free and "5" or "25"},
          {"Uploads", free and "3 files per day" or "Up to 80 files per 3 hours"},
        },
      }},
      links = {pricing, voice, files},
    }
  end
  return {
    title = data.plan_source == "unknown" and "ChatGPT plan unconfirmed" or data.plan_label or "ChatGPT",
    note = "Check your plan and workspace in ChatGPT. The Usage page shows the limits reported for this account.",
    sections = {}, links = {pricing, voice, rates},
  }
end

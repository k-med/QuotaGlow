# Claude Code, OpenRouter and Z.ai

Start with one provider. Check its reading in a terminal before adding it to a
bar. Change `--format text` to the format your bar uses, such as `--format waybar`.

| Command | What the reading means | Data source |
| --- | --- | --- |
| `quotaglow show claude --format text` | Remaining 5-hour, 7-day and optional gateway spend limits | Local Claude Code status line |
| `quotaglow show openrouter --format text` | Remaining percentage of one API key's spending cap | OpenRouter key API |
| `quotaglow show zai --format text` | Remaining 5-hour, weekly and monthly MCP allowances | Z.ai Coding Plan quota API |

Percentages round up so a fraction of a percent left still shows as 1%.
If multiple windows are present, compact mode shows the tightest one.
Use `--format json` to inspect all reported windows.

## Claude Code

Claude Code sends a JSON event to its [status line command](https://code.claude.com/docs/en/statusline).
QuotaGlow reads that event from standard input. It keeps only the percentage
and reset time for each recognized window in `rate_limits`. The event can
contain sensitive workspace and session information. Avoid saving it to disk
or including it in a bug report.

### If you have no status line

Merge the following property into `~/.claude/settings.json`. Keep any other
properties in that file. Claude Code must be able to find `quotaglow` on its
`PATH`.

```json
{
  "statusLine": {
    "type": "command",
    "command": "quotaglow ingest claude >/dev/null; quotaglow show claude --format text"
  }
}
```

### If you already have a status line

Keep your existing script. Create a separate Bash wrapper such as
`~/.claude/quotaglow-statusline.sh` and replace the example script path on
the last line with your current command, including any arguments.

```bash
#!/usr/bin/env bash
tee >(quotaglow ingest claude >/dev/null) | "$HOME/.claude/existing-statusline.sh"
```

Set just `statusLine.command` in your settings to
`bash ~/.claude/quotaglow-statusline.sh`. This sends a copy of the event to
QuotaGlow and preserves your existing script's output.

### Check the reading

After the first response in an eligible Claude Code session, run
`quotaglow show claude --format text`. The available windows depend on the
subscription or gateway. A status event without any recognized limits leaves
the last reading untouched. The panel marks it stale after 15 minutes or when
a reported reset time passes. Only a new event can update it. Sessions sharing
the same cache use the most recent valid event.

## OpenRouter and Z.ai

Each integration makes a direct HTTPS GET only when its dedicated environment
variable is present in the QuotaGlow process. General-purpose API key variables
are ignored. Neither integration follows redirects.

| Provider | Environment variable | Fixed URL |
| --- | --- | --- |
| OpenRouter | `QUOTAGLOW_OPENROUTER_API_KEY` | `https://openrouter.ai/api/v1/key` |
| Z.ai | `QUOTAGLOW_ZAI_API_KEY` | `https://api.z.ai/api/monitor/usage/quota/limit` |

### Try a single request

In Bash, use a hidden prompt so the key stays out of shell history. The
subshell discards the variable when the command finishes.

```bash
(
  read -rs -p 'OpenRouter key ' key
  printf '\n'
  QUOTAGLOW_OPENROUTER_API_KEY="$key" quotaglow show openrouter --format text
)
```

For Z.ai, change the prompt, use `QUOTAGLOW_ZAI_API_KEY` and run
`quotaglow show zai --format text`. For ongoing use, have a private wrapper
load the key from your secret manager and export the variable only to
QuotaGlow. Point the bar at the wrapper. Keep keys out of command arguments,
bar configuration, shared dotfiles and screenshots.

### OpenRouter

Use the API key whose spending cap you want to track. QuotaGlow divides
`limit_remaining` by `limit` from the [current key endpoint](https://openrouter.ai/docs/api/api-reference/api-keys/get-current-api-key).
A missing cap (`null`) shows an unavailable reading. A zero cap shows 0%.
This measures the individual key's budget. Account credits and request rate
limits are separate. For [recurring caps](https://openrouter.ai/docs/api/api-reference/api-keys/create-a-new-api-key),
reset estimates use midnight UTC, Monday for weekly caps and the first day of
the month for monthly caps.

### Z.ai

Use an international Z.ai Coding Plan key. The plugin uses the
[official quota endpoint](https://github.com/zai-org/zai-coding-plugins/blob/main/plugins/glm-plan-usage/skills/usage-query-skill/scripts/query-usage.mjs)
and follows [ZCode's quota mapping](https://github.com/zai-org/ZCode/blob/main/docs/coding-plan-quota-remaining-api.md).
Only recognized limits appear. Each `percentage` reports usage, so the panel
subtracts it from 100. A reset countdown appears when the response includes
`nextResetTime` in milliseconds. This integration only contacts `api.z.ai`.

## Cache and troubleshooting

The HTTP integrations reuse a reading for 120 seconds. Add `--refresh` to
bypass that interval. A failed refresh retains any previous reading for that
key, marks it stale and waits another 120 seconds before retrying. Check your
connection and the key available to the bar process if stale readings persist.

These providers use `$XDG_CACHE_HOME/quotaglow`, defaulting to
`~/.cache/quotaglow`. Cache files are private (mode `0600`) and contain
normalized percentages, reset times, a check timestamp and a status code.
The Claude file is `claude.json`. OpenRouter and Z.ai filenames include a
truncated hash of the key to isolate readings when you switch keys. Treat
these filenames as private too. Delete the corresponding cache file to clear
a reading. Remove the status line integration or unset the relevant variable
to stop further updates.

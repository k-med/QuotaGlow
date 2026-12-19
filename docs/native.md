# Native Noctalia panels

The three detailed widgets use Noctalia plugin API 55. Noctalia draws the widgets and attached panels, so the panels do not call Niri or require a specific terminal. See the [main guide](../README.md) for the other bars and the portable output formats.

![Three QuotaGlow usage rings in the center of the Noctalia bar on Niri](niri-bar.png)

## Connect the installed plugins

First follow the [installation instructions](../README.md). The desktop shell needs access to Python 3.11+ and the provider command for each widget you enable. Sign in using that provider’s own CLI.

With Noctalia running, list the sources. If the installer has already registered `quotaglow`, skip the second command.

```sh
noctalia msg plugins source list
noctalia msg plugins source add quotaglow path "$HOME/.local/share/quotaglow/plugins"
```

Enable the widgets you want. The source points at the installed **plugins directory**, one level above the individual manifests.

```sh
noctalia msg plugins list
noctalia msg plugins enable k-med/codex-usage
noctalia msg plugins enable k-med/google-usage
noctalia msg plugins enable k-med/grok-usage
```

Add each enabled widget to your preferred bar in Noctalia’s bar settings. The settings button in each panel opens its plugin preferences.

| Widget | Bar entry | What the collector requests |
| --- | --- | --- |
| Codex Usage | `k-med/codex-usage:usage` | `codex app-server --stdio` for quota windows, reset credits and account activity, when reported |
| Google Usage | `k-med/google-usage:usage` | `agy usage --json` for Antigravity model pools. Credits are shown only if supplied with usage |
| Grok Usage | `k-med/grok-usage:usage` | `grok agent --no-leader stdio` for usage, billing limits and auto-top-up status |

Click a widget to open **Usage**. Right-click to request a refresh. Scroll to cycle between sleek, minimal and labeled styles. Save your preferred startup style in the plugin settings. The bar ring shows the tightest remaining allowance in the primary pool. A tilde indicates a stale reading.

To update an existing installation, run `python3 install.py --apply` from the new checkout or unpacked release. Your bar layout and preferences stay in place. If the old panel is still open, reload the plugin in Noctalia.

## Read the Usage panel

The **% left** ring and reset countdown come first. The panel tracks the weekly allowance when available, otherwise the longest reported window. A tighter short-term limit can make the bar ring lower than the panel ring.

The **five-hour graph** sits above the **seven-day graph**. Both show usage over time. Hover over a bar to see the reading and its local time. Each graph has its own scale.

| Graph label | What the bars show |
| --- | --- |
| **5-hour window** or **7-day window** | The percentage used so far in the provider’s current window, from its start to now. The caption shows when it resets. |
| **Last 5 hours** or **Last 7 days** | When the provider lacks a matching reset window, the graph tracks changes since the first reading in the trailing interval. The label names the quota being measured. For example, a rise from 20% to 23.5% used on a weekly quota shows as **3.5% of weekly quota**. |

<details>
<summary>Preview Google’s model selector and Grok’s rolling five-hour graph</summary>

<br>
<a href="google-usage.png"><img src="google-usage.png" width="49%" alt="Google Antigravity with Gemini selected and a separate Claude and GPT button above the two graphs"></a>
<a href="grok-usage.png"><img src="grok-usage.png" width="49%" alt="Grok graphs showing the last five hours of spending from the weekly pool and the week so far"></a>

*Offscreen panel previews with sample data. Appearance varies with your theme.*

</details>

History builds as the collector refreshes, even with the panel closed. A trailing graph needs two readings to show a change. Empty spaces mark missing readings and a short mark at the baseline can represent zero. On Google Antigravity, switch between **Gemini** and **Claude & GPT** when both pools are available. This changes the graphs only.

Below the graphs, check the exact reset time, suggested pace and any other limits. Changing the usage target adjusts the pace without changing your account. The **Plan** tab includes reference information and links to current provider terms for your region.

## Recreate the top bar

The [desktop screenshot](niri-desktop.png) shows the three detailed widgets in a single [Noctalia capsule group](https://docs.noctalia.dev/noctalia/v5.8.0/bar/). Each percentage is paired with its reset countdown. Two pairs beside the Google icon represent two different quota windows.

1. Enable the three plugins above. Select **Sleek** in each plugin's bar style settings.
2. In the center of your top bar, arrange **Codex Usage**, **Google Usage** and **Grok Usage** in that order. Group the widgets into one capsule.
3. Set the group fill to `surface_container`, opacity to 65%, radius and padding to 10, and widget spacing to 14. The screenshot uses a bar thickness of 40 and a scale of 1.15. Colors follow the desktop theme.

If you prefer TOML, see the [matching bar example](../examples/bars/noctalia.toml). Keep your existing widgets and add `"group:quotaglow"` to your center list. Merge the capsule group and widget sections, changing the bar name if needed. Check the result with `noctalia config validate` after enabling the plugins.

## Diagnose a missing reading

The bar rereads the cache every three seconds. Each provider normally refreshes at most once per minute. A manual request has a ten-second cooldown. The first read may have no data while the worker starts. The panels mark readings stale after two minutes or a failed refresh. Check the required subcommand under your provider CLI’s `--help`. Older CLIs may lack these commands, and CLI output formats can change. The collectors never fall back to sending a chat prompt.

Run a helper directly to see its local JSON. Replace `codex` with `google` or `grok` as needed. The first command schedules a background update. Run the second once the provider has responded.

```sh
~/.local/share/quotaglow/bin/noctalia-codex-usage --refresh
~/.local/share/quotaglow/bin/noctalia-codex-usage --no-refresh --graphs
```

The `--graphs` flag includes the panel’s `quota_graphs` data. The output can contain personal usage and billing details. Keep it out of public issues and screenshots. To stop a widget, remove its bar entry and disable the plugin with, for example, `noctalia msg plugins disable k-med/codex-usage`.

## Privacy and optional settings

- Collectors use the signed-in CLI. Provider refreshes can contact the provider. The helpers store selected quota, plan, model, usage and billing fields in per-user files under `${XDG_CACHE_HOME:-$HOME/.cache}/quotaglow/{codex,google,grok}`. Noctalia stores preferences separately. The cache is local and unencrypted. Stop the widget and clear its provider directory when switching accounts.
- Each provider’s `quota-history.sqlite3` stores timestamps, pool and tier names, window lengths, resets and percentages used. New readings prune samples older than eight days. History uses the existing provider refreshes and works with local session analysis off. Two accounts on the same tier can share a history unless you clear that cache.
- Local session analysis is off by default. Starting Noctalia with `QUOTAGLOW_LOCAL_STATS=1` enables a Codex fallback to recent session log tails, local Antigravity transcript counts and CLI preferences, and local Grok session usage counts. The token indexes keep file fingerprints, metadata and numerical totals. Unset the variable and restart Noctalia to stop local analysis. Previously written cache files can remain until cleared.
- Billing fields are empty initially. If filled, the saved amount and date are passed as local process arguments, which may be visible to other users on a shared machine. Entering only a USD price enables an AUD estimate based on a public ECB exchange-rate download. That request contains no billing inputs. Leave these optional fields empty to avoid the conversion request.
- Never enter credentials into panel settings. Dashboard and guide buttons open provider sites in your browser only when clicked.

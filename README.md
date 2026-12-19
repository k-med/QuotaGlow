# QuotaGlow

**See how much AI usage you have left and when it resets.** Keep one number in your Linux bar, click for a breakdown, or compare providers in your terminal.

[Download v1.0.0](https://github.com/k-med/QuotaGlow/releases/tag/v1.0.0) · [Bar examples](docs/bars.md) · [Noctalia setup](docs/quick-widget.md) · [Privacy](#privacy) · [MIT license](LICENSE)

![QuotaGlow in Kitty showing seven synthetic readings, separate reset windows and low-quota highlights](docs/dashboard.png)

*The terminal dashboard running with synthetic data. Amber means 20% or less remains. Pink means 5% or less.*

## Try it in a minute

You need Linux, Python 3.11 or newer and a UTF-8 terminal. The command uses the Python standard library. The demo runs without signing in, reading usage caches or contacting providers.

```sh
git clone --branch v1.0.0 --depth 1 https://github.com/k-med/QuotaGlow.git
cd QuotaGlow
./bin/quotaglow dashboard --demo
./bin/quotaglow show codex --demo --format waybar
```

To install for your user, preview the changes and then apply them.

```sh
python3 install.py
python3 install.py --apply
~/.local/bin/quotaglow show codex --demo --mode dual
```

The installer puts a copy in `~/.local/share/quotaglow` and a launcher in `~/.local/bin`. It leaves bar settings, provider settings and startup files alone. Add `~/.local/bin` to your PATH if needed, or use the full launcher path.

## Will it work without Niri?

**Yes.** Niri is a compositor. QuotaGlow provides a command that bars can run on Wayland or X11. The attached Noctalia panels use Noctalia's plugin API. Choose a bar supported by your desktop. For example, [Noctalia documents startup on Niri, Hyprland and Umbriel](https://docs.noctalia.dev/noctalia/v5.8.0/getting-started/running-the-shell/).

| Interface | What you get | Setup |
| --- | --- | --- |
| Noctalia, plugin API 55 | A ring, details and settings for any one source. Starts in demo mode. | [Universal widget](docs/quick-widget.md) |
| Noctalia, plugin API 55 | Three independent panels for Codex, Antigravity and Grok. Includes pacing, plan guides and activity where available. | [Detailed panels](docs/native.md) |
| Waybar | Custom JSON module, tooltip and status colors | [JSONC](examples/bars/waybar.jsonc) · [CSS](examples/bars/waybar.css) |
| Polybar | Single-line script module on X11 | [INI](examples/bars/polybar.ini) |
| i3blocks | Full label, short label and color for i3bar or swaybar | [Configuration](examples/bars/i3blocks.conf) |
| Eww | JSON, tooltip and status class | [Yuck widget](examples/bars/eww.yuck) |
| Terminal or other command widgets | Dashboard, plain text or structured JSON | [Output reference](docs/bars.md) |

The four external bar examples use a desktop notification for details. Install `notify-send` and run a notification service for click support. Right-click requests a refresh. Scroll to switch between percentage, two windows, time to reset and risk level. The [bar guide](docs/bars.md) explains how to merge the examples into an existing configuration.

## Connect a provider

Choose a row and follow its setup guide. Only the sources you select are queried. **The first live read of a CLI source can show a dash** while the background collector starts. Check again in a few seconds.

| Source | Reading | How to connect |
| --- | --- | --- |
| `codex` | Codex rate-limit windows and resets | [Signed-in Codex CLI](docs/native.md) |
| `google` | Google Antigravity model pool | [Antigravity CLI with JSON usage](docs/native.md) |
| `grok` | Grok allowance and billing windows where reported | [Grok CLI with agent support](docs/native.md) |
| `claude` | Limits included in Claude Code status events | [Local status line](docs/providers.md#claude-code) |
| `openrouter` | Remaining share of one key's spending cap | [Opt-in key API](docs/providers.md#openrouter) |
| `zai` | Z.ai Coding Plan quotas | [Opt-in quota API](docs/providers.md#openrouter-and-zai) |
| `copilot` | Estimate against a personal monthly AI credit budget | [Import a GitHub report](#github-copilot) |
| `custom` | Up to eight windows from another tool | [Numeric JSON feed](#custom-feed) |

The compact label uses the smallest remaining percentage in the primary pool. A dash means unavailable, and a trailing `~` marks a potentially stale reading. Provider CLIs, plan eligibility and response formats can change. Treat the provider's own dashboard as the authority.

```sh
quotaglow show codex --mode dual
quotaglow dashboard codex claude google
quotaglow show claude --format json
quotaglow cycle codex
```

For a continuously updating terminal view, try `watch -c -n 30 quotaglow dashboard codex claude`. For monochrome output, set `NO_COLOR=1`. Replace the names in these examples with the providers you use.

### GitHub Copilot

Set your **own** monthly credit target. In Bash with the GitHub CLI signed in to your personal account, replace the example budget of 1,000 credits below. The [user AI credit report](https://docs.github.com/en/rest/billing/usage#get-billing-ai-credit-usage-report-for-a-user) needs access to personal billing data. Fine-grained tokens require read access to Plan.

```bash
(
  set -eo pipefail
  login=$(gh api --hostname github.com user --jq .login)
  gh api --hostname github.com --method GET \
    -H 'X-GitHub-Api-Version: 2026-03-10' \
    "/users/$login/settings/billing/ai_credit/usage" \
    -F year="$(date -u +%Y)" -F month="$(date -u +%-m)" |
    quotaglow ingest copilot --budget 1000
)
quotaglow show copilot
```

This sums gross Copilot AI credit quantities for the current UTC month. Discounts, purchased allowances and plan limits are outside this calculation. Reaching 0% means you spent your chosen budget. Run the import again to update. After a day the reading is marked stale, and a new month requires a new report. Yearly and daily reports are rejected.

### Custom feed

Have a trusted local tool write one JSON object to standard input. Try the sample with a disposable cache so you can keep your existing reading.

```sh
(
  export XDG_CACHE_HOME="$(mktemp -d)"
  printf '%s\n' '{"windows":[{"minutes":300,"remaining":73},{"minutes":10080,"remaining":42}]}' |
    quotaglow ingest custom
  quotaglow show custom --mode dual
)
```

Omit the temporary cache override to feed your bar. Give each window a unique duration in whole minutes, a remaining percentage between 0 and 100, and optionally `reset_at` in Unix seconds. Labels come from durations. Other fields are discarded. Feed updates older than 15 minutes or past a reset are marked stale. The import commands read at most 1 MiB.

## Privacy

- QuotaGlow includes no telemetry, cookie extraction or bundled account configuration. Live CLI and key-based sources can contact their respective providers. Claude, Copilot and custom imports consume data supplied on standard input.
- Keep keys out of dotfiles, configuration snippets and issue reports. The [provider guide](docs/providers.md) covers key handling and which network endpoints are used.
- Local readings are stored unencrypted under `$XDG_CACHE_HOME/quotaglow` (default `~/.cache/quotaglow`). Mode choices use `$XDG_STATE_HOME/quotaglow` (default `~/.local/state/quotaglow`). Stop the widget and clear its cache before switching accounts.
- Local session analysis is off by default. The [native guide](docs/native.md#privacy-and-optional-settings) explains the optional activity counts, billing fields and ECB currency conversion. Leave billing fields blank on shared machines because those inputs can appear in process arguments.
- For public images use `quotaglow dashboard --demo` or a single `show` command with `--demo`. Other running widgets can still show real usage. Avoid sharing provider events, raw helper output or screenshots of your live bar.

## Updates and removal

Run `python3 install.py --apply` from a new release to update. The installer refuses to replace unrelated launchers or modified installations. Keep local customizations outside the installed code directory.

To remove the software, first remove your bar entries, status line hooks and any automatic imports. Disable the Noctalia plugins you enabled and remove their local source in Noctalia. Then run `python3 install.py --uninstall --apply` from a checkout. The installer leaves your preferences and caches in place for you to keep or clear.

## Verification and contributions

Run `./check.sh` from the checkout. The offline tests use disposable homes, fake CLIs, mocked HTTPS responses and simulated bar commands. With Lua installed, the script also checks widget behavior. With Noctalia installed it lints all four plugins. The v1.0 release was checked with Noctalia 5.8.0. Live account responses and rendering on each desktop still need field testing.

See [Contributing](CONTRIBUTING.md) for how to share a reproducible example. QuotaGlow is an independent community project distributed under the [MIT license](LICENSE).

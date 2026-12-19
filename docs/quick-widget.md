# QuotaGlow for Noctalia

The [QuotaGlow plugin](../plugins/quotaglow) displays one selected provider.
The bar shows a ring and a summary. Click to see each reported quota window,
its reset countdown and any provider note. This plugin uses Noctalia plugin
API 55 and has no dependency on Niri.

## Try it with sample data

1. Follow the [installation guide](../README.md). Confirm the command works by
   running `~/.local/bin/quotaglow show codex --format json --demo`.
2. Run `noctalia msg plugins source list`. If the local `quotaglow` source is
   missing, register it with
   `noctalia msg plugins source add quotaglow path "$HOME/.local/share/quotaglow/plugins"`.
3. Enable the plugin with `noctalia msg plugins enable k-med/quotaglow`.
4. In Noctalia's bar settings, add **QuotaGlow** (`k-med/quotaglow:usage`).
   Click it, open **Provider settings** and pick a provider.

**Demo mode starts on.** Even a manual refresh reads built-in samples.
Look for the Demo label before using the widget in a public screenshot.
Other enabled widgets have their own settings and may still show live data.

## Connect a provider

| Selection | Setup |
| --- | --- |
| Codex, Google Antigravity, Grok | Use a signed-in CLI as described in the [native panels guide](native.md). The separate detailed panels are optional. |
| Claude Code, OpenRouter, Z.ai | Follow the [provider guide](providers.md) to hook up the status line or configure a dedicated environment variable. |
| GitHub Copilot, Custom | Import readings with `quotaglow ingest` using the formats in the [main guide](../README.md). |

Check the selected source in a terminal first, for example
`~/.local/bin/quotaglow show claude --format text`. Noctalia must have access to
the same provider executable or environment variables. Keep keys out of the
plugin configuration. The [plugin settings](https://docs.noctalia.dev/noctalia/v5.8.0/plugins/development/manifest/)
apply to the whole plugin, including every copy of the widget.

Turn off **Demo mode** for live readings. The widget checks every 30 seconds.
Right-click to request a refresh, or use the refresh button in the panel.
Sources fed by `ingest` need a new event for their data to change. The ring
tracks the lowest remaining percentage. The horizontal label follows the
[saved display mode](bars.md). A vertical bar uses a short percentage instead.

## Offline checks

From the repository root, run the manifest checker and the Lua smoke test.

```sh
noctalia plugins lint plugins/quotaglow
lua plugins/quotaglow/tests/smoke.lua
```

The test uses a simulated host and launches no processes. It checks the
[subprocess argument arrays](https://docs.noctalia.dev/noctalia/v5.8.0/plugins/development/runtime-api/),
demo and refresh behavior, panel actions and handling of failed reads.
Visual layout still needs a running Noctalia desktop for verification.

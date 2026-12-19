# Use QuotaGlow with your bar

The command-line reader works independently of Niri and Noctalia. Pick a bar
that works on your desktop. The [Noctalia widget](quick-widget.md) opens its
own details panel. The other examples show a status label with click actions.

Try the output first with synthetic data.

```sh
~/.local/bin/quotaglow show codex --demo --format text --mode dual
~/.local/bin/quotaglow show codex --demo --format waybar
~/.local/bin/quotaglow show codex --demo --format json
```

The [configuration snippets](../examples/bars) use **live** data. For a demo,
add `--demo` to **every** `show` command. In the right-click handler, **replace**
`--refresh` with `--demo` because these flags are mutually exclusive. To select a
different provider, change `codex` in both `show` and `cycle` commands. Adjust
the executable path throughout if you installed it elsewhere.

| Bar or widget | Setup |
| --- | --- |
| [Waybar](https://github.com/Alexays/Waybar/wiki/Module:-Custom) on Wayland | Copy the `custom/quotaglow` object from [waybar.jsonc](../examples/bars/waybar.jsonc) into your Waybar config. Append `"custom/quotaglow"` to an existing module list such as `modules-right`. Add [waybar.css](../examples/bars/waybar.css) to your stylesheet. QuotaGlow escapes the label and tooltip for Pango, so leave `escape` set to `false`. |
| [Polybar](https://github.com/polybar/polybar/wiki/Module:-script) on X11 | Add [polybar.ini](../examples/bars/polybar.ini) to your configuration. Append `quotaglow` to `modules-right` in your active bar section. The script returns a single line with Polybar action tags disabled. |
| [i3blocks](https://github.com/vivien/i3blocks) with i3bar or swaybar | Append [i3blocks.conf](../examples/bars/i3blocks.conf) to the i3blocks config. Set `status_command i3blocks` in the existing `bar { ... }` block. Keep the default raw output format for three lines of full text, short text and color. |
| [Eww](https://elkowar.github.io/eww/configuration.html) | Copy [eww.yuck](../examples/bars/eww.yuck) beside your own `eww.yuck` as `quotaglow.yuck`. Add `(include "quotaglow.yuck")` at the top level and insert `(quotaglow)` in your bar's widget tree. If using a custom configuration directory, pass that directory to the `eww poll` commands too. |
| Other command widgets | Poll `~/.local/bin/quotaglow show codex --format text`. For a custom UI, parse `--format json` and use plain-text labels. GNOME Shell and Plasma users need a widget or extension that can run commands. |

Reload your bar after merging the snippet. The examples poll every 30 seconds.
Left-click requests a desktop notification, right-click refreshes the reading
and scrolling cycles the display mode. The change may appear on the next poll.
Notifications require `notify-send` and a working desktop notification service.

## Choose what appears

Add `--mode dual` to pin a mode, or omit `--mode` to use the provider's saved
selection in live mode. Demo output defaults to `compact` and ignores saved
selections. Run `quotaglow cycle codex` to move
forward or `quotaglow cycle codex --reverse` to move back.

| Mode | Example | Meaning |
| --- | --- | --- |
| `compact` | Codex 18% | Lowest percentage remaining across reported windows |
| `dual` | Codex 5h 72% · 7d 18% | Up to two windows, including the lowest remaining percentage |
| `eta` | Codex 2d | Reset time for the window with the lowest remaining percentage |
| `risk` | Codex LOW | Status based on the same window and the provider's flags |

`—` means the requested value is missing. A trailing `~` marks a cached
reading that may be out of date. `LIMIT` means the provider reported a block.
Waybar and Eww expose the status through `class` and `alt`. Fresh readings use
`ok`, `low` (20% or less), `critical` (5% or less), or `blocked` (0% or an
explicit block). An exhausted personal Copilot budget stays `critical` because it cannot block an account. The other states are `stale` and `unavailable`.

`--format json` adds the normalized windows, flags, provider ID, display name
and note to the display fields `text`, `tooltip`, `alt`, `class` and
`percentage`. Missing percentages are JSON `null`. The Waybar format omits
that field when missing. Treat text and notes as data and keep them out of
shell commands.

## Verification

Run `python3 -m unittest discover -s tests -p test_bars.py` from the checkout.
These tests exercise all output modes, markup handling, polling and mouse
commands for all four example bars using stub programs. The example integrations
follow the linked bar documentation. Live rendering on each desktop still
needs verification.

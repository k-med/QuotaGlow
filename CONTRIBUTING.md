# Contributing to QuotaGlow

For a display problem, include the bar and version, the QuotaGlow version and the smallest command that reproduces it using `--demo`. Describe the expected and actual results. A screenshot cropped to just the demo widget is useful.

For a provider problem, include the provider command name and its version. Recreate the input by hand with invented values. Never attach workspace paths, real account identifiers, credentials, session events, chat logs, raw CLI responses or caches. If you discover a disclosure, keep sensitive details out of public issues.

## Development

Run `./check.sh` with Python 3.11 or newer, Lua 5.4 and an optional Noctalia installation. No account, API key or running bar is needed. Use `./bin/quotaglow dashboard --demo` to inspect changes locally. The release installer has an explicit file list, so include any new runtime files in `install.py`.

New sources should explain what their percentages measure and when readings expire. Prefer documented interfaces. Keep authentication opt-in, reduce raw data to the fields needed for display and include a deterministic demo. Cover fresh, stale, missing and malformed responses in tests. For additional bars, include a minimal example, setup steps and the scope of desktop testing.

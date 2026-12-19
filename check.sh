#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 -B -m unittest discover -s tests
if command -v lua >/dev/null 2>&1; then
    lua plugins/quotaglow/tests/smoke.lua
    lua tests/native.lua
else
    echo "Lua not found. Skipping simulated Noctalia checks."
fi
if command -v noctalia >/dev/null 2>&1; then
    noctalia plugins lint plugins/*
else
    echo "Noctalia not found. Skipping plugin lint."
fi

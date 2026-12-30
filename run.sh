#!/bin/sh
# Start the web prototype of the panel from a clone of the repo.
# Needs uv (https://docs.astral.sh/uv/): the first run sets up Python and the
# packages from uv.lock in .venv. Pass --lan to open the setup page from your phone.
set -e
cd "$(dirname "$0")"
if ! command -v uv >/dev/null 2>&1; then
  echo "run.sh needs uv. Install it with: brew install uv" >&2
  echo "  (or: curl -LsSf https://astral.sh/uv/install.sh | sh), then run ./run.sh again." >&2
  exit 1
fi
# Matter devices (plugs, lights, dimmers) need the Node-based Matter bridge
if [ ! -d wallvol/matter/node_modules ] && command -v npm >/dev/null 2>&1; then
  (cd wallvol/matter && npm install --silent)
fi
# --no-dev: the demo doesn't need the test tools (uv sync installs those).
# python -m, not "uv run wallvol": uv would run the wallvol/ folder as a script
exec uv run --no-dev python -m wallvol --home . "$@"

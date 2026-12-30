"""Plugins: each kind of device the panel controls is a plugin, one driver file in
wallvol/drivers/. A driver says what it is in a PLUGIN dict near the top of its file
(a plain literal: name, controls, models, connects, status, official, api). This reads those dicts
without importing the drivers (so their libraries aren't needed, and the web demo's
build stays standard-library only) for the page's Plugins tab (plugins.json). A new
driver file with a PLUGIN dict shows up there by itself; no page edits."""

import ast
import json
from pathlib import Path

DRIVERS = Path(__file__).resolve().parent / "drivers"
FIELDS = ("name", "controls", "models", "connects", "status", "official", "api")


def plugins() -> list:
    """Every driver's PLUGIN dict, with its file name as "id", in name order."""
    out = []
    for f in sorted(DRIVERS.glob("*.py")):
        for node in ast.parse(f.read_text()).body:
            if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "PLUGIN" for t in node.targets):
                meta = ast.literal_eval(node.value)
                out.append({"id": f.stem, **{k: meta[k] for k in FIELDS if k in meta}})
    return sorted(out, key=lambda p: p["name"].lower())


def plugins_json() -> str:
    return json.dumps({"plugins": plugins()}, indent=1, ensure_ascii=False) + "\n"

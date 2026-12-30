"""Every device driver is a plugin with a PLUGIN dict the Plugins tab can show, and
plugins.json is what the page reads. Fast: no browser, no server, no driver libraries.

  uv run tests/test_plugins.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from wallvol import plugins  # noqa: E402

NOT_PLUGINS = {"__init__", "base", "sim"}   # the interface, the registry and the demo devices


def main() -> None:
    found = {p["id"]: p for p in plugins.plugins()}
    drivers = {f.stem for f in plugins.DRIVERS.glob("*.py")} - NOT_PLUGINS
    assert drivers <= set(found), f"drivers without a PLUGIN dict: {sorted(drivers - set(found))}"
    for p in found.values():
        missing = [k for k in plugins.FIELDS if k not in p or (k != "official" and not p[k])]
        assert not missing, f"{p['id']}: PLUGIN is missing {missing}"
        assert isinstance(p["models"], list), f"{p['id']}: models should be a list"
        assert isinstance(p["official"], bool), f"{p['id']}: official should be True or False"
    data = json.loads(plugins.plugins_json())
    assert [p["id"] for p in data["plugins"]] == [p["id"] for p in plugins.plugins()]
    print(f"test_plugins: ok ({len(found)} plugins: {', '.join(p['name'] for p in data['plugins'])})")


if __name__ == "__main__":
    main()

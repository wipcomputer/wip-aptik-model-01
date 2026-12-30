"""Run every test, in both browser engines, and print one summary.

    uv run tests/run_all.py            # everything (about 15 minutes)
    uv run tests/run_all.py --quick    # the rules and unit tests only (seconds)
    uv run tests/run_all.py --chromium # browser tests in Chromium only

What runs:
- tests/panel_logic_test.mjs  the panel's rules (shared with the firmware), Node
- tests/test_security.py, tests/test_huum.py  unit tests
- tests/web_demo_test.py      the web demo, clicked through like a visitor
- tests/flows_test.py         the flow matrix: knobs x panels x setup paths, on the web demo and (--local) the local version
- tests/e2e_test.py           the local version, against a test server
Browser tests run in Chromium and WebKit (Safari's engine) unless --chromium.
The e2e test uses ports 8189 / 5689 and the local flow matrix 8198 / 5698 by default, so neither touches a running demo;
ports already set in the environment (WALLVOL_E2E_PORT, WALLVOL_FLOWS_PORT, ...) win, so two people's runs don't collide.
"""

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(name, cmd, env=None, ports=None):
    """ports are defaults: ports already set in the environment win, so a reviewer's run can
    use its own (e.g. WALLVOL_E2E_PORT) without colliding with yours. env (the browser) is set."""
    start = time.time()
    p = subprocess.run(cmd, cwd=ROOT, env={**(ports or {}), **os.environ, **(env or {})}, capture_output=True, text=True)
    out = (p.stdout + p.stderr).strip().splitlines()
    tail = next((l for l in reversed(out) if "passed" in l or l.startswith("ℹ pass") or ": ok" in l), out[-1] if out else "")
    ok = p.returncode == 0
    print(f"{'✓' if ok else '✗'} {name:38} {tail.strip()[:70]}  ({time.time() - start:.0f} s)")
    if not ok:
        for l in out:
            if "✗" in l or "Error" in l or "not ok" in l or "AssertionError" in l:
                print("    " + l.strip()[:200])
    return ok


def main():
    quick, chromium_only = "--quick" in sys.argv, "--chromium" in sys.argv
    py = sys.executable
    results = []
    if shutil.which("node"):
        results.append(run("panel rules (Node, shared vectors)", ["node", "--test", "tests/panel_logic_test.mjs"]))
    else:
        print("✗ panel rules: Node.js isn't installed"); results.append(False)
    results.append(run("unit: security", [py, "tests/test_security.py"]))
    results.append(run("unit: HUUM driver", [py, "tests/test_huum.py"]))
    results.append(run("unit: plugins", [py, "tests/test_plugins.py"]))
    if not quick:
        engines = ["chromium"] if chromium_only else ["chromium", "webkit"]
        e2e_env = {"WALLVOL_E2E_PORT": "8189", "WALLVOL_E2E_MATTER_PORT": "5689"}
        for b in engines:
            results.append(run(f"web demo ({b})", [py, "tests/web_demo_test.py"], {"WALLVOL_E2E_BROWSER": b}))
            if (ROOT / "tests/flows_test.py").exists():
                results.append(run(f"flow matrix, web ({b})", [py, "tests/flows_test.py"], {"WALLVOL_E2E_BROWSER": b}))
                results.append(run(f"flow matrix, local ({b})", [py, "tests/flows_test.py", "--local"], {"WALLVOL_E2E_BROWSER": b},
                                   {"WALLVOL_FLOWS_PORT": "8198", "WALLVOL_FLOWS_MATTER_PORT": "5698"}))
            results.append(run(f"local version e2e ({b})", [py, "tests/e2e_test.py"], {"WALLVOL_E2E_BROWSER": b}, e2e_env))
    failed = results.count(False)
    print(f"\n{len(results) - failed} of {len(results)} suites passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

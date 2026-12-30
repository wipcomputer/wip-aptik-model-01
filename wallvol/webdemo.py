"""The web demo: the panel's pages with wallvol/web/virtual.js standing in for
the server, so they run entirely in a browser with the demo devices only.

Used two ways, from the same code:
- the local server serves it at /web/ (next to the real thing at /local),
  so both can be compared side by side;
- tools/build_web_demo.py writes it as static files for wip.computer.

Links are made relative, so it works under any path. Standard library only
(tools/build_web_demo.py runs without the package's dependencies).
"""

import json
import re
from pathlib import Path

WEB = Path(__file__).parent / "web"
HARDWARE = WEB.parent.parent / "hardware"     # only in a clone of the repo
PAGES = ("index.html", "setup.html", "unlock.html")

# Absolute paths the local server serves, and where they live in the web demo
LINKS = [
    ('src="/api.js"', 'src="virtual.js"'),
    ('src="/panel-logic.js"', 'src="panel-logic.js"'),
    ("`/setup$", "`setup.html$"),
    ("`/setup?", "`setup.html?"),
    ("`/setup`", "`setup.html`"),
    ("'/setup'", "'setup.html'"),
    ("'/setup?", "'setup.html?"),
    ("`/unlock?", "`unlock.html?"),
    ("`/unlock$", "`unlock.html$"),
    ("`/unlock`", "`unlock.html`"),
    ("'/unlock'", "'unlock.html'"),
    ("'/unlock?", "'unlock.html?"),
    ("'/hardware/", "'hardware/"),
    ('"/hardware/', '"hardware/'),
    ('src="/vendor/', 'src="vendor/'),
]
# What must not be left in a built page (each would hit the site's root instead)
LEFTOVER = re.compile(r"""[`'"]/(?:(?:setup|unlock)(?=[`'"?$])|hardware/|vendor/|api\.js|panel-logic\.js)""")
VENDOR = WEB / "vendor"     # third-party scripts (three.js, qrcode.js), served from here, never a CDN


def build_page(name: str) -> str:
    html = (WEB / name).read_text()
    for old, new in LINKS:
        html = html.replace(old, new)
    bad = LEFTOVER.findall(html)
    if bad:
        raise ValueError(f"{name}: absolute link(s) left after the rewrite: {sorted(set(bad))}. Add them to LINKS.")
    return html


def viewer_html() -> str:
    """The 3D parts viewer (the screw easter egg leads there); its "‹ Panel demo"
    link goes back to the web demo's panel page."""
    return (HARDWARE / "viewer.html").read_text().replace('href="/local"', 'href="../index.html"').replace('"/vendor/', '"../vendor/')


def vendor_files() -> list:
    """The vendored scripts and their licenses, relative to vendor/."""
    return sorted(str(p.relative_to(VENDOR)) for p in VENDOR.rglob("*") if p.is_file())


def model_files() -> list:
    """The model files the viewer loads, relative to hardware/models/."""
    parts = json.loads((HARDWARE / "models" / "parts.json").read_text())
    return ["parts.json"] + sorted({p["file"] for entry in parts.values() for p in entry["parts"]})

"""Build the web demo: the panel's pages running in the browser with demo devices.

    python3 tools/build_web_demo.py             # writes dist/web-demo/ (standard library only)
    python3 tools/build_web_demo.py --out DIR

The output is a folder of static files with relative links, so it works under
any path on any static host (for wip.computer: rsync it to the folder its URL
should have). No server is needed. wallvol/web/virtual.js stands in for the
server and keeps every device pretend (see that file). The local server
serves the same pages at /web/ (wallvol/webdemo.py does the rewriting for
both).

What it does: copies index.html, setup.html and unlock.html with api.js
swapped for virtual.js and their absolute links (/setup, /unlock,
/hardware/...) made relative, then adds the 3D parts viewer and the models
it loads. It stops with an error if an absolute link is left over.

Preview it with:  python3 -m http.server -d dist/web-demo 8090
"""

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from wallvol import plugins, webdemo  # noqa: E402  (standard library only)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(ROOT / "dist" / "web-demo"), help="output folder (replaced)")
    out = Path(ap.parse_args().out)
    if out.exists():
        shutil.rmtree(out)
    (out / "hardware" / "models").mkdir(parents=True)

    try:
        for name in webdemo.PAGES:
            (out / name).write_text(webdemo.build_page(name))
    except ValueError as e:
        sys.exit(str(e))
    shutil.copy(webdemo.WEB / "virtual.js", out / "virtual.js")
    shutil.copy(webdemo.WEB / "panel-logic.js", out / "panel-logic.js")
    (out / "plugins.json").write_text(plugins.plugins_json())   # the Plugins tab, from the drivers
    shutil.copytree(webdemo.VENDOR, out / "vendor")               # three.js and qrcode.js, no CDN
    (out / "hardware" / "viewer.html").write_text(webdemo.viewer_html())
    for f in webdemo.model_files():
        (out / "hardware" / "models" / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(webdemo.HARDWARE / "models" / f, out / "hardware" / "models" / f)

    size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    print(f"Built {out} ({sum(1 for p in out.rglob('*') if p.is_file())} files, {size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()

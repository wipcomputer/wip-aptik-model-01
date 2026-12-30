"""Flow matrix for both versions: clicks through the combinations of knobs,
panels, the phone setup, the menu and the demo devices that have broken
before, like a person would, so a regression shows up here before anyone
sees it. The same flows run against

  web    the web demo (tools/build_web_demo.py), built into a temporary folder
         and served with Python's http.server: virtual.js is the server
  local  the local version: wallvol's own server (server.py) with a throwaway
         settings folder, at /local

on port 8098 (WALLVOL_FLOWS_PORT; the local server's Matter bridge on
WALLVOL_FLOWS_MATTER_PORT, 5698). The checks read state through /api, as
the page does, so they test whichever server answers. Each group starts with
Start over. Groups:

  1. knob counts 1, 2, 3: each knob gets its own device; the screen follows the knob
  2. one device on two knobs
  3. the phone left open while another knob's code is tapped
  4. panels: add, peeks, switch, rename, remove, devices shared between panels
  5. the menu path: MENU → Devices → + Add device
  6. demo devices: unplug (OFFLINE), plug back, "Plug in the demo devices"
  7. Master Volume once 2+ speakers are set up
  7b. the three names: Panel Name, Location Name, Device Name
  8. Start over from a busy home
  9. no JavaScript errors

  uv run tests/flows_test.py            # the web demo; add --headed to watch
  uv run tests/flows_test.py --local    # the local version
  WALLVOL_E2E_BROWSER=webkit ...        # Safari's engine
"""

import functools
import http.server
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
PORT = int(os.environ.get("WALLVOL_FLOWS_PORT", "8098"))
MATTER_PORT = int(os.environ.get("WALLVOL_FLOWS_MATTER_PORT", "5698"))
LOCAL = "--local" in sys.argv
# After a Factory reset the web demo's devices are plugged in; at home they start unplugged
FRESH_PLUGGED = not LOCAL
BASE = f"http://127.0.0.1:{PORT}"
BROWSER = os.environ.get("WALLVOL_E2E_BROWSER", "chromium")
ROOMS = ["Den", "Kitchen", "Studio", "Bedroom", "Sauna", "Backyard", "Outside Light", "Kitchen Lights"]
results = []
_page = None


def check(name, fn):
    try:
        fn()
        results.append((name, None))
        print(f"  ✓ {name}")
    except Exception as e:  # report and keep going
        results.append((name, e))
        msg = (str(e) or repr(e)).splitlines()
        if _page:
            try:
                _page.screenshot(path=f"{tempfile.gettempdir()}/flows-fail-{len(results)}.png")
            except Exception:
                pass
        print(f"  ✗ {name}: {msg[0][:300]} | {' '.join(l.strip() for l in msg[1:4])[:300]}")


def serve(folder):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Quiet, directory=folder)
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def start_local():
    """wallvol's own server with a throwaway settings folder. This interpreter and
    PYTHONPATH: run this checkout's code, whatever the venv has installed."""
    home = tempfile.mkdtemp(prefix="wallvol-flows-")
    env = {**os.environ, "WALLVOL_MATTER_PORT": str(MATTER_PORT), "PYTHONPATH": str(ROOT)}
    proc = subprocess.Popen([sys.executable, "-m", "wallvol", "--home", home, "--port", str(PORT)],
                            cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.PIPE)
    for _ in range(150):
        try:
            with urllib.request.urlopen(f"{BASE}/local", timeout=2) as r:
                if r.status == 200:
                    return proc
        except Exception:
            time.sleep(0.2)
    proc.kill()
    raise RuntimeError("local server didn't start")


def main():
    if LOCAL:
        server = start_local()
        stop = lambda: (server.terminate(), server.wait(timeout=10))
    else:
        out = tempfile.mkdtemp() + "/web-demo"
        subprocess.run([sys.executable, str(ROOT / "tools/build_web_demo.py"), "--out", out], check=True, stdout=subprocess.DEVNULL)
        httpd = serve(out)
        stop = httpd.shutdown
    print(f"Flow matrix: the {'local version (server.py)' if LOCAL else 'web demo (virtual.js)'}")
    expect.set_options(timeout=6000)
    with sync_playwright() as pw:
        browser = getattr(pw, BROWSER).launch(headless="--headed" not in sys.argv)
        ctx = browser.new_context(viewport={"width": 1500, "height": 1300})
        page = ctx.new_page()
        global _page
        _page = page
        page.on("dialog", lambda d: d.accept())
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(BASE + ("/local" if LOCAL else "/"))

        # ---------------------------------------------------------------- helpers
        OPEN = re.compile(r"\bopen\b")
        phone_loc = page.frame_locator("#phoneFrame")
        knob = lambda i: page.locator(".knob").nth(i)
        card = lambda did: page.locator(f".ddev[data-id='{did}']")
        pills = page.locator("#tabs .tab:not(.add):not(#remove):not(#reset) .pname")   # one per panel: its name
        on_pill = page.locator("#tabs .tab.on .pname")                                 # (the pill is name | knobs)
        add_pill = page.locator("#tabs .tab", has_text="+ Add panel")
        js = lambda expr, arg=None: page.evaluate(expr, arg)
        # What the server says, fetched by the page itself (on /local it adds the API token)
        api = lambda path: page.evaluate("p => fetch(p).then(r => r.json())", path)
        panels_now = lambda: api("/api/panels")["panels"]
        in_home = lambda: len([d for d in api("/api/demo")["devices"] if d["set_up"]])   # devices set up in the home
        def src():
            """Where the phone's page is now (its address follows the target knob without a reload)."""
            f = frame()
            if f:   # from inside the page: WebKit doesn't report replaceState in a frame to frame.url
                try:
                    return f.evaluate("() => location.href")
                except Exception:
                    return f.url or ""
            return page.locator("#phoneFrame").get_attribute("src") or ""

        def src_until(ok, what, timeout=6.0):
            """The phone's address once ok(address) holds: right after a tap the phone may still be
            loading its new page (WebKit is slower), so the old address isn't the answer yet."""
            end = time.time() + timeout
            while True:
                s = src()
                if ok(s) or time.time() > end:
                    assert ok(s), f"{what}: {s}"
                    return s
                time.sleep(0.15)

        def frame():
            """The phone's setup page (an iframe of the same site)."""
            for f in page.frames:
                if f.parent_frame is not None and re.search(r"/setup(\.html)?\?", f.url):   # web: setup.html, local: /setup
                    return f
            return None

        def phone_text():
            try:
                return (frame().evaluate("() => document.body.innerText") or "").replace("\n", " / ")[:200]
            except Exception:
                return "?"

        def phone_until(body, arg=None, knob_i=None, timeout=10, what=""):
            """Run JS in the phone's page until it returns something truthy. With knob_i, only
            on a setup page for that knob (so a page about to be replaced is never used)."""
            # (the page's button is in its HTML before its script wires it up: wait for the script)
            fn = ("(a) => { if (document.readyState === 'loading') return null; "
                  "if (a.knob !== null && new URLSearchParams(location.search).get('knob') !== String(a.knob)) return null; "
                  + body + " }")
            deadline = time.time() + timeout
            while time.time() < deadline:
                f = frame()
                if f:
                    try:
                        r = f.evaluate(fn, {"arg": arg, "knob": knob_i})
                        if r:
                            return r
                    except Exception:
                        pass   # navigating
                time.sleep(0.1)
            raise AssertionError(f"phone: no {what or body[:60]} (knob {knob_i}); src={src()!r}; shows: {phone_text()!r}")

        def phone_click(selector, text=None, knob_i=None, timeout=10):
            """Click an element in the phone, by selector and (for rows and buttons) its exact name."""
            return phone_until("""
                const name = e => { const n = e.querySelector('.name'); return ((n ? n.firstChild.textContent : e.textContent) || '').trim(); };
                const el = [...document.querySelectorAll(a.arg.sel)].find(e => !e.disabled && !e.hidden && (a.arg.text === null || name(e) === a.arg.text));
                if (!el) return null;
                el.click();
                return true;""", {"sel": selector, "text": text}, knob_i, timeout, f"{selector} {text or ''}")

        def sections_of(name, knob_i=None):
            """Every section a device is listed under, e.g. ["Wall Panel 1 · Default Knob 1 Target", "Installed on Aptik"]."""
            return [sec for n, sec in phone_items(knob_i) if n == name]

        def sections_of_master(knob_i=None):
            """The sections the Master Volume row is listed under."""
            return phone_until("""
                const rows = [...document.querySelectorAll('.item[data-master]')];
                if (!rows.length) return null;
                return rows.map(e => { const n = e.closest('.list').previousElementSibling; return n ? n.textContent.trim() : ''; });""",
                None, knob_i, 10, "the Master Volume row")

        def phone_items(knob_i=None):
            """The device rows the phone lists: [(name, the section it's under)], e.g.
            ("Den", "Wall Panel 1 · Default Knob 1 Target"), ("Den", "Installed on Aptik"),
            ("Studio", "On your network · not installed on Aptik")."""
            return phone_until("""
                const rows = [...document.querySelectorAll('.item[data-i]')];
                if (!rows.length) return null;
                const section = e => { let n = e.closest('.list').previousElementSibling; return n && n.classList.contains('section') ? n.textContent.trim() : ''; };
                return rows.map(e => [e.querySelector('.name').firstChild.textContent.trim(), section(e)]);""",
                None, knob_i, 15, "device list")

        def open_phone():
            """Tap the setup code on the screen; the phone opens."""
            page.locator("#screen").click()
            expect(page.locator("#phone")).to_have_class(OPEN, timeout=5000)
            return src()

        def wait_knob(k, room, timeout=8000):
            page.wait_for_function("([k, room]) => !!state.knobs[k] && !!state.knobs[k].speaker && (state.knobs[k].speaker.location || state.knobs[k].speaker.room) === room",
                                   arg=[k, room], timeout=timeout)

        def setup_device(name, knob_i, first=False):
            """The whole phone flow: (first-time setup only) Join Network; pick the
            device; Install on Aptik (or Save); back on the list with its note, and the panel's knob
            shows it. The phone stays open on the list (phone_closed() taps Done)."""
            expect(page.locator("#phone")).to_have_class(OPEN, timeout=5000)
            if first:
                phone_click("#next", "Join Network", knob_i)
            phone_click(".item[data-i]", name, knob_i, timeout=15)
            phone_click("#next", None, knob_i)                     # Install on Aptik, or Save
            phone_until("const n = document.getElementById('added'); return n && n.textContent.includes(a.arg)",
                        name, knob_i, 10, f"'✓ {name} …' back on the list")
            wait_knob(knob_i, name)

        def install(name, knob_i):
            """Install a device from the phone's list without touching any knob's default (the knob
            already has one): it's back on the list under Installed on Aptik."""
            before = actives()
            phone_click(".item[data-i]", name, knob_i, timeout=15)
            phone_click("#next", None, knob_i)
            phone_until("const n = document.getElementById('added'); return n && n.textContent.includes(a.arg + ' installed on Aptik')",
                        name, knob_i, 10, f"'✓ {name} installed on Aptik'")
            assert actives() == before, f"installing {name} changed a default: {before} → {actives()}"

        def drag_to_knob(name, slot_knob, knob_i):
            """Hold a device on the phone's list and drop it on this panel's knob slot: it becomes
            that knob's default."""
            f = frame()
            src_box = f.locator(".item[data-i], .item[data-master]", has_text=name).first.bounding_box()
            dst_box = f.locator(f".slot[data-knob='{slot_knob}']").first.bounding_box()
            page.mouse.move(src_box["x"] + 60, src_box["y"] + src_box["height"] / 2)
            page.mouse.down(); time.sleep(0.55)                   # hold
            page.mouse.move(dst_box["x"] + 60, dst_box["y"] + dst_box["height"] / 2, steps=12)
            page.mouse.up()
            wait_knob(slot_knob, name)

        def push(i, wait=0.5):
            """One push of knob i (and let the click gap pass, so it isn't counted with the next)."""
            knob(i).click()
            time.sleep(wait)

        def triple(i):
            for _ in range(3):
                knob(i).click()
            expect(page.locator(".menu .title")).to_have_text("MENU", timeout=5000)

        def menu_labels():
            return js("() => [...document.querySelectorAll('#menuList li')].map(li => (li.querySelector('.label').firstChild.textContent || '').replace(' ●', '').trim())")

        def menu_pick(label):
            page.locator("#menuList li", has=page.locator(".label", has_text=re.compile("^" + re.escape(label)))).first.click()

        def devices_menu(i):
            """Triple-click knob i, then MENU → Devices."""
            triple(i)
            menu_pick("Devices")
            expect(page.locator(".menu .title")).to_have_text(re.compile(r"^(DEVICES|KNOB \d)$"), timeout=3000)

        def close_menu():
            if js("() => state.menu !== null"):
                for _ in range(4):                              # ‹ Back up to the top, then out
                    if not js("() => state.menu !== null"):
                        break
                    menu_pick("‹ Back")
            page.wait_for_function("() => state.menu === null", timeout=3000)

        def add_via_menu(i):
            """MENU → Devices → + Add device for knob i: the screen shows Add Device."""
            devices_menu(i)
            menu_pick("+ Add device")
            expect(page.locator("#setupTitle")).to_have_text("Add Device", timeout=5000)
            page.wait_for_function("k => state.adding && state.addKnob === k", arg=i, timeout=3000)

        def set_knobs(n):
            """The + / − on the last knob's insert, one knob at a time, until there are n."""
            for _ in range(3):
                cur = page.locator(".knob").count()
                if cur == n:
                    break
                page.locator("#knobAdd" if cur < n else "#knobRemove").click()
                expect(page.locator(".knob")).to_have_count(cur + (1 if cur < n else -1), timeout=5000)
            expect(page.locator(".knob")).to_have_count(n, timeout=5000)
            page.wait_for_function("n => state.knobs.length === n", arg=n, timeout=5000)

        def phone_closed():
            """The phone closes: Done on its device list if it's still open there."""
            if OPEN.search(page.locator("#phone").get_attribute("class") or ""):
                f = frame()
                try:
                    if f and f.evaluate("() => document.getElementById('next').textContent === 'Done'"):
                        f.click("#next")
                except Exception:
                    pass
            expect(page.locator("#phone")).not_to_have_class(OPEN, timeout=6000)
            page.wait_for_function("() => !document.getElementById('phone').classList.contains('closing')", timeout=5000)   # and the panel has slid back

        def set_plugged(did, on):
            """Tick or untick a demo device's Plugged in box, and wait until the card shows it
            (under load a click can land while the card is redrawn: try again)."""
            page.locator("#tabDevices").click()                # the cards are on Virtual Devices
            box = card(did).locator(".plug")
            for _ in range(3):
                try:
                    box.set_checked(on, timeout=4000)
                    break
                except Exception:
                    time.sleep(0.5)
            expect(box).to_be_checked(checked=on, timeout=5000)
            page.locator("#tabAptik").click()                  # back to the panel

        def actives(p=0):
            return [k["speaker"]["id"] if k["speaker"] else None for k in panels_now()[p]["knobs"]]

        def start_over():
            page.locator("#tabLog").click()                     # "Factory reset" sits under the chip log
            so = page.locator("#startOver")
            if so.is_visible():
                so.click()                      # the confirm is accepted
            else:                               # hidden on a factory-fresh home: the same call, then a reload
                js("() => post('/api/start-over')")
                page.reload()
            expect(page.locator("#display")).to_have_class(re.compile(r"\bsetup-mode\b"), timeout=8000)
            expect(page.locator("#setupTitle")).to_have_text(re.compile(r"\.$"), timeout=8000)
            expect(pills).to_have_count(1, timeout=5000)
            page.wait_for_function("() => state.configured === false && state.knobs.length === 1", timeout=5000)
            phone_closed()
            if not FRESH_PLUGGED:                    # at home the demo devices start unplugged
                page.locator("#tabDevices").click()  # (Plug them all in is on Virtual Devices)
                page.locator("#plugAll").click()
                expect(page.locator(".ddev.off")).to_have_count(0, timeout=5000)
                page.locator("#tabAptik").click()

        def fresh_with_den():
            """Start over, then the first-time setup puts Den on knob 1."""
            start_over()
            open_phone()
            src_until(lambda s: "mode=add" not in s and "knob=0" in s, "first-time setup on knob 1")
            setup_device("Den", 0, first=True)
            expect(page.locator("#room")).to_have_text("Den", timeout=5000)
            expect(page.locator("#display")).not_to_have_class(re.compile(r"\bsetup-mode\b"))
            phone_closed()

        def assert_empty_knob(i):
            """Knob i (of several) has no device: Add Device, KNOB i+1, and a push doesn't pick one."""
            push(i)
            expect(page.locator("#display")).to_have_class(re.compile(r"\bsetup-mode\b"), timeout=3000)
            expect(page.locator("#setupTitle")).to_have_text("Add Device", timeout=8000)   # Hello gives way (slow under load)
            expect(page.locator("#setupKnob")).to_have_text(f"KNOB {i + 1}")
            push(i, wait=1.0)                   # a single push must not assign a device
            expect(page.locator("#setupTitle")).to_have_text("Add Device")
            assert js("k => !state.knobs[k].speaker", i), f"a push on knob {i + 1} assigned a device"
            assert actives()[i] is None, actives()

        def tap_code_for(i):
            """Tap the setup code on the screen: the phone opens on adding a device for knob i."""
            open_phone()
            return src_until(lambda s: f"knob={i}" in s and "mode=add" in s, f"adding on knob {i + 1}")

        # ------------------------------------------------------------------ 1
        print("1. Knob counts 1, 2, 3")
        check("start over, then the first-time setup (Wi-Fi first, Join Network) puts Den on knob 1", fresh_with_den)

        def two_knobs_empty():
            set_knobs(2)
            assert_empty_knob(1)
        check("2 knobs: knob 2 shows Add Device and KNOB 2; a push doesn't pick a device", two_knobs_empty)

        def knob2_code():
            tap_code_for(1)
        check("tapping knob 2's code opens the phone with knob=1 (mode=add, no Wi-Fi steps)", knob2_code)

        def knob2_setup():
            setup_device("Kitchen", 1)
            phone_closed()
            assert actives() == ["demo-den", "demo-kitchen"], actives()
        check("set up Kitchen on knob 2; knob 1 keeps Den", knob2_setup)

        def three_knobs():
            set_knobs(3)
            assert_empty_knob(2)
            tap_code_for(2)
            setup_device("Studio", 2)
            phone_closed()
            assert actives() == ["demo-den", "demo-kitchen", "demo-studio"], actives()
        check("3 knobs: knob 3 shows Add Device / KNOB 3, its code opens knob=2, set up Studio", three_knobs)

        def screen_follows():
            for i, room in [(0, "Den"), (1, "Kitchen"), (2, "Studio"), (0, "Den"), (2, "Studio")]:
                push(i)
                expect(page.locator("#room")).to_have_text(room, timeout=3000)
                expect(page.locator("#kdots")).to_have_text(f"KNOB {i + 1}")
                assert js("() => state.focus") == i
        check("the screen follows the knob you touch (room and KNOB n)", screen_follows)

        def reload_keeps_knobs():
            page.reload()
            expect(page.locator(".knob")).to_have_count(3, timeout=5000)
            for i, room in enumerate(["Den", "Kitchen", "Studio"]):
                wait_knob(i, room)
        check("a reload keeps 3 knobs, each with its own device", reload_keeps_knobs)

        # ------------------------------------------------------------------ 2
        print("2. One device on two knobs")
        check("start over with Den on knob 1", fresh_with_den)

        def reuse():
            set_knobs(2)
            assert_empty_knob(1)
            tap_code_for(1)
            secs = sections_of("Den", 1)
            assert "Wall Panel 1 · Default Knob 1 Target" in secs and "Installed on Aptik" in secs, f"Den: on knob 1 and installed: {secs}"
            setup_device("Den", 1)
            assert actives() == ["demo-den", "demo-den"], actives()
            for i in (0, 1):
                push(i)
                expect(page.locator("#room")).to_have_text("Den", timeout=3000)
                expect(page.locator("#display")).not_to_have_class(re.compile(r"\b(offline|setup-mode)\b"))
        check("Den, already on knob 1, can be set up on knob 2 too", reuse)

        # ------------------------------------------------------------------ 3
        print("3. The phone left open")
        check("start over with Den on knob 1", fresh_with_den)

        def left_open_finished():
            set_knobs(3)
            push(1)
            tap_code_for(1)
            setup_device("Kitchen", 1)                            # back on the list: the phone stays open
            assert js("() => document.getElementById('phone').classList.contains('open')"), "the phone closed"
            # knob 3 is touched and its code tapped: the open phone moves to knob 3
            knob(2).click()
            open_phone()
            src_until(lambda s: "knob=2" in s, "the finished phone didn't move to knob 3")
            time.sleep(3.2)                                       # past the close that was pending
            expect(page.locator("#phone")).to_have_class(OPEN)
            src_until(lambda s: "knob=2" in s, "the phone left knob 3")
            setup_device("Bedroom", 2)
            assert actives() == ["demo-den", "demo-kitchen", "demo-bedroom"], actives()
            phone_closed()
        check("finish knob 2, and before the phone closes tap knob 3's code: it stays open on knob 3, Bedroom goes on knob 3", left_open_finished)

        check("start over with Den on knob 1", fresh_with_den)

        def left_open_unfinished():
            set_knobs(3)
            push(1)
            tap_code_for(1)
            phone_items(1)                                        # knob 2's device list is showing
            push(2)                                               # now knob 3, also empty
            expect(page.locator("#setupKnob")).to_have_text("KNOB 3", timeout=3000)
            open_phone()
            src_until(lambda s: "knob=2" in s, "the open phone stayed on knob 2's setup")
            setup_device("Studio", 2)
            assert actives() == ["demo-den", None, "demo-studio"], actives()
            phone_closed()
        check("phone open on knob 2's setup; touch knob 3 and tap its code: the phone switches, Studio goes on knob 3", left_open_unfinished)


        # ------------------------------------------------------------------ 4
        print("4. Panels")
        check("start over with Den on knob 1", fresh_with_den)

        def peeks(n):
            expect(page.locator(".peek")).to_have_count(n, timeout=5000)

        def add_panels():
            expect(pills).to_have_text(["Wall Panel 1"])
            expect(page.locator("#tabs #remove")).to_have_count(0)
            expect(page.locator("#tabs #reset")).to_have_text("Reset Wall Panel 1")     # a set-up panel can be reset
            peeks(0)
            add_pill.click()
            expect(pills).to_have_text(["Wall Panel 1", "Wall Panel 2"], timeout=5000)
            expect(on_pill).to_have_text("Wall Panel 2")
            expect(page.locator("#tabs #remove")).to_have_text("− Remove Wall Panel 2")
            expect(page.locator("#tabs #reset")).to_have_count(0)              # a factory-fresh one has nothing to reset
            peeks(1)
            add_pill.click()
            expect(pills).to_have_text(["Wall Panel 1", "Wall Panel 2", "Wall Panel 3"], timeout=5000)
            expect(on_pill).to_have_text("Wall Panel 3")
            peeks(2)
            add_pill.click()                                      # a fourth: still only two peek out
            expect(pills).to_have_count(4, timeout=5000)
            peeks(2)
            expect(page.locator("#tabs #remove")).to_have_text("− Remove Wall Panel 4")
            page.locator("#tabs #remove").click()
            expect(pills).to_have_text(["Wall Panel 1", "Wall Panel 2", "Wall Panel 3"], timeout=5000)
            peeks(2)
            expect(on_pill).to_have_text("Wall Panel 1", timeout=5000) # back on the first panel
            expect(page.locator("#display")).not_to_have_class(re.compile(r"\bsetup-mode\b"))
            order = js("() => [...document.querySelectorAll('#tabs .tab')].map(b => b.id || b.textContent)")
            assert order[-3:] == ["+ Add panel", "remove", "reset"], f"pills should end + Add panel, − Remove, Reset: {order}"
            expect(page.locator("#tabs #remove")).to_have_text("− Remove Wall Panel 1")
            expect(page.locator("#tabs #reset")).to_have_text("Reset Wall Panel 1")
        check("+ Add panel: pills Wall Panel 2, Wall Panel 3; peeks = min(2, panels - 1); a 4th is removed again", add_panels)

        def peek_switch():
            phone_closed()
            for k in (1, 0, 1, 1):                                # each peek's visible right edge
                p = page.locator(".peek").nth(k)
                want = p.get_attribute("title").removeprefix("Switch to ")
                p.scroll_into_view_if_needed()     # mouse.click at raw coordinates doesn't scroll
                bx = p.bounding_box()
                page.mouse.click(bx["x"] + bx["width"] - 6, bx["y"] + bx["height"] / 2)
                expect(on_pill).to_have_text(want, timeout=5000)
                peeks(2)
            on_pill.click()
        check("clicking a peek's visible edge switches to that panel (pill and Settings tab follow)", peek_switch)

        def rename():
            pills.filter(has_text="Wall Panel 2").click()
            expect(on_pill).to_have_text("Wall Panel 2", timeout=5000)
            on_pill.dblclick()
            inp = page.locator("#tabs .tab input")
            expect(inp).to_be_visible(timeout=3000)
            inp.fill("Office")
            inp.press("Enter")
            expect(on_pill).to_have_text("Office", timeout=5000)
            expect(page.locator("#tabs #remove")).to_have_text("− Remove Office")
            assert panels_now()[1]["name"] == "Office"
            on_pill.dblclick()                                    # Escape cancels
            inp.fill("Nope")
            inp.press("Escape")
            expect(on_pill).to_have_text("Office", timeout=5000)
            expect(inp).to_have_count(0)
            time.sleep(1.7)                                       # a poll comes and goes
            expect(on_pill).to_have_text("Office")
            assert panels_now()[1]["name"] == "Office", panels_now()[1]["name"]
            on_pill.dblclick()                                    # empty: the default label again
            inp.fill("")
            inp.press("Enter")
            expect(on_pill).to_have_text("Wall Panel 2", timeout=5000)
            assert panels_now()[1]["name"] is None
        check("double-click a pill to rename: Enter saves, Escape cancels, empty restores 'Wall Panel 2'", rename)

        def rename_room_panel():
            pills.filter(has_text="Wall Panel 1").click()
            expect(on_pill).to_have_text("Wall Panel 1", timeout=5000)
            on_pill.dblclick()
            inp = page.locator("#tabs .tab input")
            inp.fill("Hall")
            inp.press("Enter")
            expect(on_pill).to_have_text("Hall", timeout=5000)
            on_pill.dblclick()
            inp.fill("")
            inp.press("Enter")
            expect(on_pill).to_have_text("Wall Panel 1", timeout=5000) # the default name again
        check("a set-up panel renamed and cleared goes back to Wall Panel 1, not to what it controls", rename_room_panel)

        def shared_devices():
            pills.filter(has_text="Wall Panel 2").click()
            expect(on_pill).to_have_text("Wall Panel 2", timeout=5000)
            open_phone()
            phone_click("#next", "Join Network", 0)
            secs = sections_of("Den", 0)
            assert secs == ["Wall Panel 1 · Default Knob Target", "Installed on Aptik"] or ("Installed on Aptik" in secs and any(s.startswith("Wall Panel 1 · Default Knob") for s in secs)), \
                f"Den (on panel 1) should show on panel 1's knob and as installed: {secs}"
            setup_device("Kitchen", 0)
            expect(on_pill).to_have_text("Wall Panel 2", timeout=5000)  # never named after what it controls
            phone_closed()
            devices_menu(0)
            labels = menu_labels()
            assert "Den" in labels and "Kitchen" in labels, labels
            close_menu()
            pills.filter(has_text="Wall Panel 1").click()
            expect(on_pill).to_have_text("Wall Panel 1", timeout=5000)
            wait_knob(0, "Den")
            devices_menu(0)
            labels = menu_labels()
            assert "Kitchen" in labels, f"Kitchen (set up on panel 2) isn't offered on panel 1: {labels}"
            close_menu()
        check("devices set up on one panel are offered on the others (phone list and Devices menu)", shared_devices)

        def remove_panels():
            pills.filter(has_text="Wall Panel 3").click()
            expect(on_pill).to_have_text("Wall Panel 3", timeout=5000)
            expect(page.locator("#tabs #remove")).to_have_text("− Remove Wall Panel 3")
            page.locator("#tabs #remove").click()
            expect(pills).to_have_text(["Wall Panel 1", "Wall Panel 2"], timeout=5000)
            peeks(1)
            pills.filter(has_text="Wall Panel 2").click()
            expect(on_pill).to_have_text("Wall Panel 2", timeout=5000)
            expect(page.locator("#tabs #remove")).to_have_text("− Remove Wall Panel 2")
            page.locator("#tabs #remove").click()
            expect(pills).to_have_text(["Wall Panel 1"], timeout=5000)
            expect(page.locator("#tabs #remove")).to_have_count(0)
            peeks(0)
            assert len(panels_now()) == 1
            devices_menu(0)
            assert "Kitchen" in menu_labels(), menu_labels()      # the home's devices stay
            close_menu()
        check("'− Remove {name}' removes the panel shown; gone with one panel left; the home keeps its devices", remove_panels)

        def reset_pill():
            expect(page.locator("#tabs #reset")).to_have_text("Reset Wall Panel 1")
            page.locator("#tabs #reset").click()                  # the confirm is accepted
            expect(page.locator("#display")).to_have_class(re.compile(r"\bsetup-mode\b"), timeout=5000)
            expect(page.locator("#setupTitle")).to_have_text(re.compile(r"\.$"), timeout=5000)
            page.wait_for_function("() => state.configured === false", timeout=5000)
            expect(pills).to_have_text(["Wall Panel 1"], timeout=5000)
            expect(page.locator("#tabs #reset")).to_have_count(0)
            assert actives() == [None], actives()
            assert in_home() == 2, "the home's devices should stay after a panel reset"
            open_phone()
            phone_click("#next", "Join Network", 0)
            assert all("Installed on Aptik" in sections_of(d, 0) for d in ("Den", "Kitchen")), phone_items(0)
            page.locator("#phoneClose").click()
        check("'Reset Wall Panel 1' factory-resets the panel (Hello again, pill gone); the home keeps Den and Kitchen", reset_pill)

        # ------------------------------------------------------------------ 5
        print("5. The menu path")
        check("start over with Den on knob 1", fresh_with_den)

        def menu_add_one_knob():
            add_via_menu(0)
            expect(page.locator("#setupKnob")).to_have_text("")   # one knob: no KNOB n
            tap_code_for(0)
            install("Studio", 0)                                  # Den stays the default...
            drag_to_knob("Studio", 0, 0)                          # ...until Studio is dragged onto the knob
            expect(page.locator("#room")).to_have_text("Studio", timeout=5000)
            assert actives() == ["demo-studio"], actives()
            # two speakers installed: Master Volume is offered with them, and can be a knob's default
            assert "Installed on Aptik" in sections_of_master(0), phone_items(0)
            drag_to_knob("Master Volume", 0, 0)
            assert actives() == ["master"], actives()
            drag_to_knob("Studio", 0, 0)                          # and back
            assert actives() == ["demo-studio"], actives()
            phone_closed()
        check("one knob: MENU → Devices → + Add device; install Studio (Den stays), drag it onto the knob; Master Volume too", menu_add_one_knob)

        def menu_add_empty_knob():
            set_knobs(2)
            push(1)
            add_via_menu(1)                                       # three clicks on an empty knob still open the menu
            expect(page.locator(".menu .title")).to_have_count(1)
            expect(page.locator("#setupKnob")).to_have_text("KNOB 2")
            tap_code_for(1)
            setup_device("Bedroom", 1)
            assert actives() == ["demo-studio", "demo-bedroom"], actives()
            expect(page.locator("#room")).to_have_text("Bedroom", timeout=5000)
            phone_closed()
        check("2 knobs: the menu on empty knob 2 → + Add device shows KNOB 2; Bedroom goes on knob 2 only", menu_add_empty_knob)

        def menu_switch_back():
            push(1)
            devices_menu(1)
            expect(page.locator(".menu .title")).to_have_text("KNOB 2")
            menu_pick("Den")
            wait_knob(1, "Den")
            assert actives() == ["demo-studio", "demo-den"], actives()
            expect(page.locator("#display")).not_to_have_class(re.compile(r"\bmenu-mode\b"), timeout=3000)
        check("MENU → Devices on knob 2 switches knob 2 to Den, knob 1 untouched", menu_switch_back)

        # ------------------------------------------------------------------ 6
        print("6. Demo devices")
        check("start over with Den on knob 1", fresh_with_den)

        def unplug_offline():
            set_knobs(2)
            push(1)
            tap_code_for(1)
            setup_device("Kitchen", 1)
            phone_closed()
            page.locator("#tabDevices").click()
            set_plugged("demo-den", False)
            expect(card("demo-den")).to_have_class(re.compile(r"\boff\b"), timeout=3000)
            push(0)
            expect(page.locator("#display")).to_have_class(re.compile(r"\boffline\b"), timeout=5000)
            expect(page.locator(".no-speaker")).to_be_visible()
            push(1)                                               # Kitchen, on knob 2, is still there
            expect(page.locator("#display")).not_to_have_class(re.compile(r"\boffline\b"), timeout=3000)
            push(0)
            expect(page.locator("#display")).to_have_class(re.compile(r"\boffline\b"), timeout=3000)
            set_plugged("demo-den", True)
            expect(page.locator("#display")).not_to_have_class(re.compile(r"\boffline\b"), timeout=5000)
            expect(page.locator("#room")).to_have_text("Den")
            page.wait_for_function("() => state.knobs[0].connected", timeout=5000)
        check("unplug Den (on knob 1): OFFLINE on knob 1 only; plug it back in: it reconnects", unplug_offline)

        def plug_in_from_setup():
            set_plugged("demo-grill", False)
            expect(card("demo-grill")).to_have_class(re.compile(r"\boff\b"), timeout=3000)
            push(0)
            add_via_menu(0)
            tap_code_for(0)
            names = [n for n, _ in phone_items(0)]
            assert "Backyard" not in names, f"the unplugged grill (Backyard) is still listed: {names}"
            phone_click("#plugDemo", "Plug in the demo devices", 0)
            phone_until("return [...document.querySelectorAll('.item[data-i] .name')].some(n => n.firstChild.textContent.trim() === 'Backyard')",
                        None, 0, 15, "Backyard (the grill) back in the list")
            phone_until("return !document.getElementById('plugDemo')", None, 0, 5, "'Plug in the demo devices' gone")
            expect(page.locator(".ddev.off")).to_have_count(0, timeout=3000)
            install("Backyard", 0)
            expect(page.locator("#room")).to_have_text("Den")       # installing doesn't change the default
            phone_closed()
        check("unplug the grill: setup leaves it out and offers 'Plug in the demo devices', which brings it back", plug_in_from_setup)

        # ------------------------------------------------------------------ 7
        print("7. Master Volume")
        check("start over with Den on knob 1", fresh_with_den)

        def no_master_with_one():
            devices_menu(0)
            assert "Master Volume" not in menu_labels(), menu_labels()
            close_menu()
            add_via_menu(0)
            tap_code_for(0)
            install("Sauna", 0)                                  # a sauna isn't a speaker
            phone_closed()
            devices_menu(0)
            assert "Master Volume" not in menu_labels(), menu_labels()
            close_menu()
        check("no Master Volume with one speaker (plus a sauna)", no_master_with_one)

        def master_with_two():
            add_via_menu(0)
            tap_code_for(0)
            install("Kitchen", 0)
            phone_closed()
            devices_menu(0)
            labels = menu_labels()
            assert "Master Volume" in labels, labels
            menu_pick("Master Volume")
            wait_knob(0, "Master Volume")
            expect(page.locator("#room")).to_have_text("Master Volume", timeout=3000)
            expect(page.locator("#reading")).to_have_text("2 SPEAKERS", timeout=5000)
        check("Master Volume appears in Devices once 2 speakers are set up, and controls both", master_with_two)

        # ------------------------------------------------------------------ 7b
        print("7b. Names: Panel Name, Location Name, Device Name")

        def three_names():
            """Setup asks for all three. A demo device starts as its card shows it: Location Name =
            where it is (Bedroom), Device Name = what it is (Sonos Five). The screen shows the location
            over the model; Settings → Names shows all three."""
            start_over()
            on_pill.dblclick()                                           # Parker's order: rename the pill first
            page.locator("#tabs .tab input").fill("Test")
            page.locator("#tabs .tab input").press("Enter")
            expect(on_pill).to_have_text("Test", timeout=5000)
            open_phone()
            phone_click("#next", "Join Network", 0)
            phone_click(".back", None, 0, timeout=15)                    # step 2's Back (even mid-scan): Wi-Fi again
            phone_until("return document.getElementById('next').textContent === 'Join Network' && !document.querySelector('.back')",
                        None, 0, 8, "Wi-Fi again, and it stays (a finished scan doesn't take over)")
            time.sleep(1.5)                                              # past when the scan would have finished
            phone_until("return document.getElementById('next').textContent === 'Join Network'", None, 0, 3, "still on Wi-Fi")
            phone_click("#next", "Join Network", 0)
            phone_click(".item[data-i]", "Bedroom", 0, timeout=15)
            phone_until("return !!document.getElementById('pname')", None, 0, 8, "step 3 (the names)")
            phone_click(".back", None, 0, timeout=8)                     # step 3's Back: the device list again
            phone_click(".item[data-i]", "Bedroom", 0, timeout=15)
            labels = phone_until("""const l = [...document.querySelectorAll('.field label')].map(e => e.textContent);
                                    return l.length >= 3 && l.slice(0, 3);""", None, 0, 8, "the three name fields")
            assert labels == ["Panel Name", "Location Name", "Device Name"], labels
            vals = [frame().input_value(f"#{i}") for i in ("pname", "loc", "room")]
            assert vals == ["Test", "Bedroom", "Sonos Five"], vals        # the location is the device's, not the pill's
            frame().fill("#pname", "Hall wall")
            assert frame().input_value("#loc") == "Bedroom"                # typing a panel name doesn't touch it
            frame().fill("#loc", "Upstairs")
            phone_click("#next", "Install on Aptik", 0)
            phone_until("const n = document.getElementById('added'); return n && n.textContent.includes('Upstairs installed on Aptik')",
                        None, 0, 10, "'✓ Upstairs installed on Aptik …' back on the list")
            expect(on_pill).to_have_text("Hall wall", timeout=5000)                # the Panel Name
            expect(page.locator("#room")).to_have_text("Upstairs", timeout=5000)   # the Location Name
            expect(page.locator("#roomSub")).to_have_text("Sonos Five")           # what it is
            page.locator("#phoneClose").click()
            phone_closed()
            triple(0)
            menu_pick("Settings")
            menu_pick("Names")
            # the panel shows a code for the iPhone; tapping it stands in for the scan
            expect(page.locator("#setupTitle")).to_have_text("Change names", timeout=5000)
            expect(page.locator("#setupHint")).to_have_text("Scan with iPhone")
            expect(page.locator("#phone")).not_to_have_class(OPEN)
            page.locator("#screen").click()
            expect(page.locator("#phone")).to_have_class(OPEN, timeout=5000)
            src_until(lambda s: "mode=rename" in s, "the names page on the phone")
            vals = phone_until("""const v = ['pname', 'rloc', 'rname'].map(i => document.getElementById(i));
                                  return v.every(Boolean) && v.map(e => e.value);""", None, None, 8, "the Names screen")
            assert vals == ["Hall wall", "Upstairs", "Sonos Five"], vals
            phone_click("#next", "Save")                           # saved in place: a note, not a new screen
            phone_until("const m = document.getElementById('saved'); return m && !m.hidden && document.getElementById('rname');",
                        None, None, 8, "the Saved note on the Names screen")
            page.locator("#phoneClose").click()
            phone_closed()
        check("setup and Settings → Names: Panel Name, Location Name, Device Name; demo defaults like its card (Bedroom / Sonos Five)", three_names)

        # ------------------------------------------------------------------ 8
        print("8. Start over")

        def busy_home():
            set_knobs(2)
            add_pill.click()
            expect(pills).to_have_count(2, timeout=5000)
            page.locator("#tabDevices").click()
            set_plugged("demo-studio", False)
            expect(card("demo-studio")).to_have_class(re.compile(r"\boff\b"), timeout=3000)
            open_phone()                                          # the phone open on panel 2's setup
        check("a busy home: 2 knobs, 2 panels, a device unplugged, the phone open", busy_home)

        def start_over_clean():
            page.locator("#tabLog").click()
            page.locator("#startOver").click()
            page.locator("#tabDevices").click()                 # the devices are checked below
            expect(page.locator("#setupTitle")).to_have_text(re.compile(r"\.$"), timeout=8000)   # Hello. (in some language)
            expect(page.locator("#display")).to_have_class(re.compile(r"\bsetup-mode\b"))
            expect(pills).to_have_text(["Wall Panel 1"], timeout=5000)
            expect(page.locator("#tabs #remove")).to_have_count(0)
            expect(page.locator("#tabs #reset")).to_have_count(0)
            expect(page.locator(".peek")).to_have_count(0)
            expect(page.locator(".knob")).to_have_count(1, timeout=5000)
            expect(page.locator("#phone")).not_to_have_class(OPEN)
            expect(page.locator(".ddev")).to_have_count(8)
            expect(page.locator(".ddev.off")).to_have_count(0 if FRESH_PLUGGED else 8, timeout=3000)
            for did in ("demo-den", "demo-kitchen", "demo-studio", "demo-sauna"):
                expect(card(did)).to_contain_text("not set up" if FRESH_PLUGGED else "Unplugged")
            assert in_home() == 0
            assert len(panels_now()) == 1 and actives() == [None], actives()
            assert js("() => state.configured") is False
            page.locator("#tabAptik").click()                   # back to the panel to tap its code
            open_phone()
            src_until(lambda s: "mode=add" not in s, "a first-time setup again")
            phone_until("return document.body.innerText.includes('Set up your Aptik') && document.getElementById('next').textContent === 'Join Network'",
                        None, 0, 8, "Set up your Aptik with Join Network (Wi-Fi first, no intro screen)")
            page.locator("#phoneClose").click()
        check("Start over: Hello screen, 1 panel, 1 knob, all 8 demo devices back as they start, nothing set up", start_over_clean)

        # ------------------------------------------------------------------ 9
        print("9. Errors")

        def no_errors():
            real = [e for e in errors if "due to access control checks" not in e]
            assert not real, real[:5]
        check("no JavaScript errors", no_errors)

        browser.close()
    stop()
    failed = [n for n, e in results if e]
    print(f"\n{len(results) - len(failed)} passed, {len(failed)} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

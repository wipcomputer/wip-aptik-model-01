"""End-to-end test of the web prototype: clicks through the panel and the phone
setup like a person would, in a real (headless) Chromium.

Runs its own server on port 8099 (WALLVOL_E2E_PORT) with a throwaway settings folder and Matter
port, so it never touches your demo. Needs the network scan to work (it uses
the demo devices, so no real device is changed).

  uv sync && uv run playwright install chromium webkit
  uv run tests/e2e_test.py            # add --headed to watch; WALLVOL_E2E_BROWSER=webkit for Safari's engine
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
# Ports from the environment, so two runs (e.g. a reviewer's and yours) don't collide
PORT = int(os.environ.get("WALLVOL_E2E_PORT", "8099"))
MATTER_PORT = int(os.environ.get("WALLVOL_E2E_MATTER_PORT", "5599"))
BASE = f"http://127.0.0.1:{PORT}"
results = []
_page = None


def check(name, fn):
    try:
        fn()
        results.append((name, None))
        print(f"  ✓ {name}")
    except Exception as e:  # report and keep going
        results.append((name, e))
        try:
            _page.screenshot(path=f"/tmp/e2e-fail-{len(results)}.png")
        except Exception:
            pass
        msg = (str(e) or repr(e)).splitlines()
        hint = " | ".join(l.strip() for l in msg[-3:]) if len(msg) > 1 else ""
        print(f"  ✗ {name}: {msg[0][:200]} {hint[:200]}")


TOKEN = ""   # the server's per-launch API token, read from its settings folder


def api(path):
    req = urllib.request.Request(BASE + path, headers={"X-Wallvol-Token": TOKEN})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def raw(path, method="GET", body=None, headers=None, port=PORT):
    """A request with exactly these headers; returns the HTTP status."""
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=body, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def panel():
    return api("/api/panels")["panels"][0]


def start_server(home):
    global TOKEN
    # This interpreter (uv run's .venv) and PYTHONPATH: run this checkout's code, even if the
    # venv has another one installed
    env = {**os.environ, "WALLVOL_MATTER_PORT": str(MATTER_PORT), "PYTHONPATH": str(ROOT)}
    proc = subprocess.Popen([sys.executable, "-m", "wallvol", "--home", home, "--port", str(PORT)],
                            cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.PIPE)
    for _ in range(100):
        try:
            TOKEN = (Path(home) / "credentials" / "api-token").read_text().strip()
            api("/api/panels")
            return proc
        except Exception:
            time.sleep(0.2)
    raise RuntimeError("test server didn't start")


def main(headed=False):
    home = tempfile.mkdtemp(prefix="wallvol-e2e-")
    server = start_server(home)
    try:
        with sync_playwright() as pw:
            # WALLVOL_E2E_BROWSER=webkit runs it in Safari's engine (chromium by default)
            browser = getattr(pw, os.environ.get("WALLVOL_E2E_BROWSER", "chromium")).launch(headless=not headed)
            page = browser.new_context(viewport={"width": 1600, "height": 1300}).new_page()   # a context: /web/ opens a second tab in it
            global _page
            _page = page
            page.on("dialog", lambda d: d.accept())       # confirm() for resets
            errors = []
            # WebKit reports a poll cut off by a deliberate reload or navigation as a page
            # error ("... due to access control checks") even though the page catches it
            page.on("pageerror", lambda e: None if "due to access control checks" in str(e) and "/api/" in str(e)
                    else errors.append(str(e)))
            page.goto(BASE + "/")
            phone = page.frame_locator("#phoneFrame")
            check("the title says this is the local demo (not the web demo)", lambda: [
                expect(page.locator(".caption")).to_have_text("Aptik, Model 1"),
                expect(page.locator("#heroKind")).to_have_text("Local Demo"),
                expect(page.locator("#heroCtas")).to_be_hidden()])
            check("wip.computer's header (GitHub link) and footer; the QR hint on a new panel", lambda: [
                expect(page.locator(".site-header")).to_contain_text("WORK IN PROGRESS"),
                expect(page.locator(".site-header__gh")).to_be_visible(),
                expect(page.locator(".site-footer")).to_contain_text("WIP Computer, Inc."),
                expect(page.locator("#qrHint")).to_be_visible(timeout=3000)])

            def web_beside_local():
                assert page.url.endswith("/local"), page.url          # / goes to /local
                html = urllib.request.urlopen(BASE + "/web/", timeout=10).read().decode()
                assert 'src="virtual.js"' in html and "wallvol-token" not in html, "the web demo never gets the API token"
                before = page.evaluate("() => ({...localStorage})")
                web = page.context.new_page()
                web.goto(BASE + "/web/")
                expect(web.locator("#heroKind")).to_have_attribute("aria-label", "The missing control knob.")
                expect(web.locator("#yours")).to_contain_text("Make it yours")
                expect(web.locator(".ddev")).to_have_count(8)
                keys = web.evaluate("() => Object.keys({...localStorage})")
                web.close()
                assert any(k.startswith("wallvol.web.virtual.") for k in keys), keys
                after = page.evaluate("() => ({...localStorage})")
                changed = {k for k in set(before) | set(after) if before.get(k) != after.get(k) and not k.startswith("wallvol.web.")}
                assert not changed, f"the web demo changed the local panel's storage: {changed}"
            check("/web/ is the web demo beside /local: no token, its own browser storage", web_beside_local)

            print("Security")
            def api_locked_down():
                tok = {"X-Wallvol-Token": TOKEN, "Content-Type": "application/json"}
                assert raw("/api/panels") == 403, "no token"
                assert raw("/api/panels", headers={"X-Wallvol-Token": "wrong"}) == 403, "wrong token"
                assert raw("/api/panels", headers={"X-Wallvol-Token": TOKEN}) == 200, "right token"
                # a website posting blind: text/plain, no token / with a token but text/plain
                assert raw("/api/start-over", "POST", b"{}", {"Content-Type": "text/plain"}) in (403, 415)
                assert raw("/api/start-over", "POST", b"{}", {**tok, "Content-Type": "text/plain"}) == 415
                assert raw("/api/units", "POST", b'{"units":"F"}', {**tok, "Origin": "https://evil.example"}) == 403
                # DNS rebinding: an attacker's host name pointing at us
                assert raw("/api/panels", headers={**tok, "Host": f"evil.example:{PORT}"}) == 421
                assert raw("/", headers={"Host": f"evil.example:{PORT}"}) == 421
                # the Matter bridge answers only the server (secret) on its own host name
                assert raw("/nodes", port=MATTER_PORT) == 403, "bridge without secret"
            check("API: token, JSON + origin, host allowlist; Matter bridge needs its secret", api_locked_down)

            def token_only_for_this_computer():
                html = page.request.get(BASE + "/").text()
                assert 'name="wallvol-token"' in html, "local page gets the token"
            check("pages loaded on this computer carry the token", token_only_for_this_computer)

            def error_shown_as_text():
                # a device's error text (e.g. a Sonos HTTP 500 body) must never run as HTML
                page.evaluate("""() => { const k = state.knobs[0] || newKnob(); state.knobs[0] = k;
                    Object.assign(state, { configured: true });
                    k.speaker = { id: 'x', room: 'X', brand: 'X', name: 'X', control: 'level' };
                    k.connected = false; k.error = '<img src=x onerror="window.pwned=1">'; render(); }""")
                time.sleep(0.5)
                assert page.evaluate("() => window.pwned") is None, "error text ran as HTML"
                expect(page.locator("#status .s-conn").first).to_contain_text("<img src=x")
                page.reload()
            check("a device's error text is shown as text, never run", error_shown_as_text)

            print("Setup")
            def knob_turns_on_setup_screen():
                # a real knob turns whatever the screen shows: here, the SET UP code
                face = page.locator(".knob .face").first
                before = face.evaluate("e => e.style.transform")
                page.locator(".knob").first.focus()
                page.keyboard.press("ArrowUp"); page.keyboard.press("ArrowUp")
                after = face.evaluate("e => e.style.transform")
                assert before != after and "rotate(" in after, (before, after)
            check("the knob visibly turns even on the setup screen", knob_turns_on_setup_screen)
            check("new panel shows the setup code", lambda: expect(page.locator("#setupTitle")).to_have_text(re.compile(r"\.$")))   # "Hello." in some language

            def open_phone_and_scan():
                page.locator("#screen").click()
                expect(page.locator("#phone")).to_have_class("phone open")
                phone.get_by_role("button", name="Join Network").click()
                expect(phone.get_by_text("Add by code or account")).to_be_visible(timeout=40000)
            check("phone setup reaches the device list", open_phone_and_scan)
            check("list has the account and code options", lambda: [
                expect(phone.locator("#addMatter")).to_be_visible(),
                expect(phone.locator("#addHuum")).to_be_visible(),
                expect(phone.locator("#addTraeger")).to_be_visible()])
            check("demo devices aren't on the network until plugged in", lambda: [
                expect(phone.locator(".item", has_text="· demo")).to_have_count(0),
                expect(phone.locator("#plugDemo")).to_be_visible(),
                expect(page.locator(".ddev.off")).to_have_count(8)])

            def huum_wrong_login():
                phone.locator("#addHuum").click()
                expect(phone.get_by_role("heading", name="Connect a HUUM sauna")).to_be_visible()
                phone.locator("#auser").fill("nobody@example.com")
                phone.locator("#apass").fill("wrong")
                phone.get_by_role("button", name="Sign In").click()
                expect(phone.locator(".error")).to_contain_text("HUUM rejected", timeout=30000)
            check("HUUM sauna opens sign-in and reports a wrong login", huum_wrong_login)

            def traeger_screen():
                page.locator("#phoneFrame").evaluate("f => f.contentWindow.scan()")
                expect(phone.locator("#addTraeger")).to_be_visible(timeout=40000)
                phone.locator("#addTraeger").click()
                expect(phone.get_by_role("heading", name="Connect a Traeger grill")).to_be_visible()
            check("Traeger grill opens its sign-in", traeger_screen)

            def traeger_wrong_login():
                phone.locator("#auser").fill("nobody@example.com")
                phone.locator("#apass").fill("wrong-Password1")
                phone.get_by_role("button", name="Sign In").click()
                expect(phone.locator(".error")).to_be_visible(timeout=30000)
            check("Traeger reports a wrong login", traeger_wrong_login)

            def matter_bad_code():
                page.locator("#phoneFrame").evaluate("f => f.contentWindow.scan()")
                expect(phone.locator("#addMatter")).to_be_visible(timeout=40000)
                phone.locator("#addMatter").click()
                phone.locator("#mcode").fill("123")
                phone.get_by_role("button", name="Add Device").click()
                expect(phone.locator(".error")).to_contain_text("11-digit")
            check("Matter device asks for a valid pairing code", matter_bad_code)

            def demo_setup():
                page.locator("#phoneFrame").evaluate("f => f.contentWindow.scan()")
                expect(phone.locator("#plugDemo")).to_be_visible(timeout=40000)
                phone.locator("#plugDemo").click()            # plugs them all in and scans again
                item = phone.locator(".item", has_text="Outside Light")
                expect(item).to_contain_text("Matter plug · demo", timeout=40000)
                expect(page.locator(".ddev.off")).to_have_count(0, timeout=3000)
                item.click()
                phone.get_by_role("button", name="Install on Aptik").click()
                expect(phone.locator("#added")).to_contain_text("installed on Aptik", timeout=20000)   # back on the list
                expect(page.locator("#room")).to_have_text("Outside Light", timeout=10000)
                phone.get_by_role("button", name="Done").click()
                expect(page.locator("#phone")).not_to_have_class(re.compile(r"\bopen\b"), timeout=6000)
            check("'Plug in the demo devices' puts them on the network; one sets up end to end", demo_setup)

            def demo_unplug():
                page.locator("#tabDevices").click()             # the demo devices' tab
                plug = page.locator(".ddev[data-id='demo-outside-light'] .plug")
                plug.uncheck()
                expect(page.locator("#display")).to_have_class(re.compile(r"\boffline\b"), timeout=8000)
                plug.check()
                expect(page.locator("#display")).not_to_have_class(re.compile(r"\boffline\b"), timeout=8000)
                page.locator("#tabAptik").click()                # back to the panel
            check("unplugging a demo device shows OFFLINE; plugging it back reconnects", demo_unplug)
            page.locator("#tabLog").click()                     # the knobs at a glance and the log

            def tabs_in_order():
                assert page.locator("#tabsDemo button").all_inner_texts() == ["Virtual Aptik", "Virtual Devices", "Real-time Log", "Build of Materials"]
                assert page.locator("#tabsAbout button").all_inner_texts() == ["Works With", "UI/UX Considerations"]   # no Run at home locally
                expect(page.locator("#panePanel")).to_have_count(0)
                page.locator("#tabHelp").click()
                expect(page.locator("#paneHelp")).to_be_visible()
                expect(page.locator("#paneHelp h4").first).to_have_text("We have opinions")   # new considerations go at the top
                expect(page.locator("#helpKnob")).to_contain_text("Master Volume moves all your speakers together, each from its own level.")
                expect(page.locator("#panePlugins")).to_be_hidden()               # its own row swaps
                expect(page.locator("#paneLog")).to_be_visible()                  # the demo's row keeps its tab
                page.reload()
                expect(page.locator("#paneAptik")).to_be_visible(timeout=5000)     # every load opens on the panel
                expect(page.locator("#paneDevices")).to_be_hidden()
                page.locator("#tabLog").click()
                expect(page.locator("#status")).to_be_visible()
                expect(page.locator("#log")).to_be_visible()
                expect(page.locator("#startOver")).to_have_text("Factory reset virtual Aptik")   # under the log
            check("tabs: Virtual Aptik (opens on every load), Virtual Devices, Real-time Log, Parts; Works With, UI/UX below", tabs_in_order)

            def plugins_tab():
                page.locator("#tabPlugins").click()
                for name in ("HomePod", "Sonos", "Syng", "Matter", "HUUM sauna", "Traeger"):
                    expect(page.locator(".pcard b", has_text=name).first).to_be_visible(timeout=5000)
                expect(page.locator(".pcard .pico")).to_have_count(6)                # the phone's device icons, not a check or wrench
                expect(page.locator(".pcard[data-id='matter'] .pconn")).to_contain_text("Official")   # it's said in words
                expect(page.locator(".pcard[data-id='homepod'] .pconn")).to_contain_text("Workaround")
                expect(page.locator("#toMake")).to_have_text(re.compile(r"Make a plugin"))      # the call to action
                expect(page.locator("#pluginPrompt")).to_contain_text("CONTRIBUTING.md")
                expect(page.locator("#pluginPrompt")).to_contain_text("for my [device name].")    # the placeholder shows
                page.locator("#tabAptik").click()
            check("Plugins: a card per driver, read from the drivers' PLUGIN dicts (plugins.json)", plugins_tab)

            def knob_plus_minus():
                expect(page.locator("#knobCount")).to_have_count(0)               # not in Settings any more
                expect(page.locator(".knob")).to_have_count(1)
                expect(page.locator("#knobRemove")).to_be_hidden()                # one knob: only +
                ins, add = page.locator(".insert.left").last.bounding_box(), page.locator("#knobAdd").bounding_box()
                cx, cy = add["x"] + add["width"] / 2, add["y"] + add["height"] / 2
                assert abs(cx - (ins["x"] + ins["width"])) < 3 and abs(cy - (ins["y"] + ins["height"])) < 3, (add, ins)   # on the insert's corner
                page.locator("#knobAdd").click()
                expect(page.locator(".knob")).to_have_count(2, timeout=5000)
                expect(page.locator("#knobRemove")).to_be_visible()
                assert page.locator(".insert.left").last.locator("#knobAdd").count() == 1   # moved to the last knob
                page.locator("#knobAdd").click()
                expect(page.locator(".knob")).to_have_count(3, timeout=5000)
                expect(page.locator("#knobAdd")).to_be_hidden()                   # three: only −
                page.locator("#knobRemove").click()
                page.locator("#knobRemove").click()
                expect(page.locator(".knob")).to_have_count(1, timeout=5000)
            check("+ / − on the last knob's insert corner: 1 to 3 knobs (only + at 1, only − at 3)", knob_plus_minus)

            def status_per_knob():
                expect(page.locator("#status .status")).to_have_count(3)             # all three, always
                expect(page.locator("#status .status.off")).to_have_count(2)         # the two this panel doesn't have
                page.locator("#knobAdd").click()
                expect(page.locator("#status .status.off")).to_have_count(1, timeout=5000)
                expect(page.locator("#status .s-head").nth(1)).to_have_text("Knob 2")
                page.locator("#knobRemove").click()
                expect(page.locator("#status .status.off")).to_have_count(2, timeout=5000)
            check("Real-time Log: three knob cards, the ones the panel doesn't have greyed out", status_per_knob)

            def size_behind_tape():
                expect(page.locator("#panePanel .size")).to_have_count(0)      # not a panel setting any more
                expect(page.locator("#sizePop")).to_be_hidden()
                tape, plate = page.locator("#tape").bounding_box(), page.locator("#plate").bounding_box()
                assert tape["x"] + tape["width"] <= plate["x"], (tape, plate)   # on the panel's left
                page.locator("#tape").click()
                expect(page.locator("#sizePop")).to_be_visible()
                before = page.locator("#sizeLabel").text_content()
                page.locator("#bigger").click()
                expect(page.locator("#sizeLabel")).not_to_have_text(before)
                page.locator("#sizeReset").click()
                expect(page.locator("#sizeLabel")).to_have_text(before)
                page.locator("#calibrate").click()
                expect(page.locator("#card")).to_be_visible()                  # the credit-card outline, in the pop-up
                page.keyboard.press("Escape")
                expect(page.locator("#sizePop")).to_be_hidden()
                page.locator("#tape").click()
                expect(page.locator("#card")).to_be_hidden()                   # closing put it away
                page.mouse.click(5, 5)                                         # a click elsewhere closes it
                expect(page.locator("#sizePop")).to_be_hidden()
            check("Size lives behind the tape measure on the panel's left: − / + / Reset / Actual size…", size_behind_tape)

            def rename_panel():
                pill = page.locator("#tabs .tab.on")
                expect(pill).to_have_text(re.compile(r"^Wall Panel 1\s*1 Knob$"))     # name | knob count
                pill.locator(".pname").dblclick()
                field = page.locator("#tabs .tab .pname input")                     # only the name is edited
                expect(field).to_be_focused()
                expect(pill.locator(".pknobs")).to_have_text("1 Knob")
                field.fill("Kitchen wall")
                field.press("Enter")
                expect(pill.locator(".pname")).to_have_text("Kitchen wall", timeout=5000)
                assert panel()["name"] == "Kitchen wall", panel()
                page.locator("#knobAdd").click()                                     # the count follows + / −
                expect(pill.locator(".pknobs")).to_have_text("2 Knobs", timeout=5000)
                page.locator("#knobRemove").click()
                expect(pill.locator(".pknobs")).to_have_text("1 Knob", timeout=5000)
                pill.locator(".pname").dblclick()
                page.locator("#tabs .tab input").fill("")
                page.locator("#tabs .tab input").press("Enter")              # empty: back to Wall Panel 1
                expect(pill.locator(".pname")).to_have_text("Wall Panel 1", timeout=5000)
            check("a pill is name | knob count; double-clicking edits only the name; empty goes back", rename_panel)

            print("Panel")
            def knob_turn():
                page.locator("#knob, .knob").first.focus()
                page.keyboard.press("ArrowUp")
                time.sleep(1)
                assert panel()["knobs"][0]["volume"] == 100, panel()["knobs"][0]
            check("turning the knob right switches the light on", knob_turn)

            def first_lock_sets_code():
                page.keyboard.down("l"); time.sleep(6.4); page.keyboard.up("l")
                expect(page.locator(".code .title")).to_have_text("SET CODE")
                page.keyboard.type("1234")
                expect(page.locator(".code .title")).to_have_text("CONFIRM CODE")
                page.keyboard.type("1234")
                time.sleep(1)
                assert panel()["locked"] and panel()["has_passcode"], panel()
            check("first hold asks SET CODE / CONFIRM CODE, then locks", first_lock_sets_code)

            def wrong_then_right_code():
                page.locator("#screen").click()
                expect(page.locator(".code .title")).to_have_text("ENTER CODE")
                page.keyboard.type("0000")
                expect(page.locator("#codeMsg")).to_have_text("WRONG CODE")
                page.keyboard.type("1234")
                time.sleep(1)
                assert not panel()["locked"], panel()
            check("wrong code refused, right code unlocks", wrong_then_right_code)

            def nfc_unlock():
                page.keyboard.down("l"); time.sleep(6.4); page.keyboard.up("l")
                time.sleep(1)
                assert panel()["locked"]
                page.locator("#tabLog").click()
                expect(page.locator("#nfc")).to_be_visible(timeout=5000)
                page.locator("#nfc").click()
                phone.get_by_role("button", name="Unlock with Face ID").click()
                expect(phone.get_by_role("heading", name="Unlocked")).to_be_visible(timeout=10000)
                time.sleep(2)
                assert not panel()["locked"]
            check("Tap iPhone (NFC) unlocks with a signed message", nfc_unlock)

            print("Master Volume")
            def post(path, body):
                req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(),
                                             headers={"Content-Type": "application/json", "X-Wallvol-Token": TOKEN}, method="POST")
                with urllib.request.urlopen(req, timeout=60) as r:
                    return json.load(r)

            def levels():
                return {d["id"]: d for d in panel()["devices"]}

            def master_menu():
                # two demo speakers at 40 and 20, so there's something to balance
                pid = panel()["id"]
                api(f"/api/panels/{pid}/setup/scan")
                for sid, level in (("demo-studio", 20), ("demo-kitchen", 40)):
                    post(f"/api/panels/{pid}/setup/finish", {"speaker": sid, "knob": 0})
                    time.sleep(0.5)
                    post(f"/api/panels/{pid}/volume", {"level": level, "knob": 0})
                time.sleep(2)
                names = [d["room"] for d in panel()["devices"]]
                assert "Master Volume" in names, names
                knob = page.locator(".knob").first
                for _ in range(3):
                    knob.click()
                expect(page.locator(".menu .title")).to_have_text("MENU", timeout=5000)
                page.locator("#menuList li", has_text="Devices").click()
                expect(page.locator("#menuList")).to_contain_text("Master Volume", timeout=5000)
                page.locator("#menuList li", has_text="Master Volume").click()
                time.sleep(2)
                assert panel()["knobs"][0]["speaker"]["id"] == "master", panel()["knobs"][0]
            check("triple-click opens the menu → Devices, which offers Master Volume", master_menu)

            def master_keeps_balance():
                page.locator(".knob").first.focus()
                for _ in range(5):
                    page.keyboard.press("ArrowUp")   # +10 % on the loudest
                time.sleep(2)
                k = panel()["knobs"][0]
                assert round(k["volume"]) == 50, k
            check("Master Volume shows the loudest speaker's level after turning", master_keeps_balance)

            def master_scaled_both():
                # read each speaker through the API by pointing knob 0 at it in turn
                pid = panel()["id"]
                got = {}
                for sid in ("demo-kitchen", "demo-studio"):
                    post(f"/api/panels/{pid}/select", {"speaker": sid, "knob": 0})
                    time.sleep(1.5)
                    got[sid] = round(panel()["knobs"][0]["volume"])
                assert got == {"demo-kitchen": 50, "demo-studio": 25}, got
                post(f"/api/panels/{pid}/select", {"speaker": "master", "knob": 0})
            check("both speakers moved together, keeping their 2:1 balance", master_scaled_both)


            print("Sauna start / stop")
            def wake_screen():
                """Wake the screen if it's asleep (a tap on an awake screen dims it now)."""
                if "off" in (page.locator("#display").get_attribute("class") or "").split():
                    page.locator("#screen").click(position={"x": 8, "y": 8}); time.sleep(0.3)

            def long_press(locator, seconds=2.9):
                box = locator.bounding_box()
                page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
                page.mouse.down(); time.sleep(seconds); page.mouse.up()

            def sauna_knob_sets_target_only():
                pid = panel()["id"]
                post(f"/api/panels/{pid}/setup/finish", {"speaker": "demo-sauna", "knob": 0})
                time.sleep(2)
                post(f"/api/panels/{pid}/volume", {"level": 0, "knob": 0})   # make sure it's off
                time.sleep(2)
                expect(page.locator("#powerLabel")).to_have_text("HOLD TO START", timeout=5000)
                page.locator(".knob").first.focus()
                page.keyboard.press("ArrowUp"); page.keyboard.press("ArrowUp")
                time.sleep(1.5)
                assert panel()["knobs"][0]["volume"] == 0, panel()["knobs"][0]
            check("turning the knob on an off sauna only sets the target", sauna_knob_sets_target_only)

            def sauna_long_press_starts():
                wake_screen()
                long_press(page.locator("#powerBtn"))
                time.sleep(1.5)
                assert panel()["knobs"][0]["volume"] > 0, panel()["knobs"][0]
            check("long press starts the sauna", sauna_long_press_starts)

            def sauna_timer():
                # the session countdown under the ring, and the ring nearly full
                expect(page.locator("#powerLabel")).to_have_text(re.compile(r"^[23]:\d\d:\d\d$"), timeout=8000)
                off = float(page.locator("#timerLeft").evaluate("e => parseFloat(e.style.strokeDashoffset)"))
                assert 0 <= off < 5, off
            check("a running sauna shows a draining ring and the time left", sauna_timer)

            def units_screen():
                wake_screen()
                page.locator("#number").click(); page.locator("#number").click()
                expect(page.locator(".menu .title")).to_have_text("UNITS")
                page.locator("#menuList li", has_text="°C").click()
                time.sleep(1.5)
                assert api("/api/panels")["units"] == "C"
                f = panel()["knobs"][0]["volume"]          # target in % of 110-195 °F
                c = round(((110 + f / 100 * 85) - 32) * 5 / 9)
                expect(page.locator("#number")).to_contain_text(str(c))
                page.locator("#number").click(); page.locator("#number").click()
                page.keyboard.press("ArrowLeft")            # knob works on the units screen too (up the list)
                page.locator(".knob").first.click()
                time.sleep(1.5)
                assert api("/api/panels")["units"] == "F"
            check("double-tapping the temperature switches °F / °C (touch and knob)", units_screen)

            def sauna_list():
                wake_screen()
                page.locator("#room").click()
                expect(page.locator(".menu .title")).to_have_text("KNOB TARGET")
                expect(page.locator("#menuList")).to_contain_text("Sauna")
                expect(page.locator("#menuList")).not_to_contain_text("+ Add sauna")   # off for now (one sauna)
                expect(page.locator("#menuList")).not_to_contain_text("Kitchen")   # no speakers or lights
                page.locator("#menuList li", has_text="‹ Back").click()
                expect(page.locator("#display")).not_to_have_class(re.compile(r"menu-mode"))
                wake_screen()
                page.locator("#roomSub").click()                  # the line under the name opens it too
                expect(page.locator(".menu .title")).to_have_text("KNOB TARGET")
                page.locator("#menuList li", has_text="‹ Back").click()
                expect(page.locator("#display")).not_to_have_class(re.compile(r"menu-mode"))
                # Change names: a code for the iPhone instead of typing with the knob
                if re.search(r"\bopen\b", page.locator("#phone").get_attribute("class") or ""):
                    page.locator("#phoneClose").click()
                    page.wait_for_function("() => !document.getElementById('phone').classList.contains('closing')", timeout=5000)
                wake_screen()
                page.locator("#room").click()
                page.locator("#menuList li", has_text="Change names").click()
                expect(page.locator("#setupTitle")).to_have_text("Change names")
                expect(page.locator("#setupHint")).to_have_text("Scan with iPhone")
                expect(page.locator("#display")).to_have_class(re.compile(r"setup-mode"))
                assert "mode=rename" in page.evaluate("() => qrFor"), "the code isn't the names link"
                expect(page.locator("#phone")).not_to_have_class(re.compile(r"\bopen\b"))
                page.locator(".knob").first.click()               # a push puts it away
                expect(page.locator("#display")).not_to_have_class(re.compile(r"setup-mode"), timeout=3000)
                time.sleep(0.5)                                   # past the click gap
                wake_screen()
                page.locator("#room").click()
                page.locator("#menuList li", has_text="Change names").click()
                page.locator("#screen").click()                   # "scanned": the names page opens on the phone
                expect(page.locator("#phone")).to_have_class(re.compile(r"\bopen\b"), timeout=5000)
                assert "mode=rename" in page.locator("#phoneFrame").get_attribute("src")
                expect(page.locator("#display")).not_to_have_class(re.compile(r"setup-mode"))
                page.locator("#phoneClose").click()
            check("tapping the name lists every sauna (no + Add sauna for now)", sauna_list)

            def sauna_short_tap_does_nothing():
                wake_screen()
                page.locator("#powerBtn").click()
                time.sleep(1.5)
                assert panel()["knobs"][0]["volume"] > 0, panel()["knobs"][0]
            check("a short tap doesn't stop it", sauna_short_tap_does_nothing)

            def sauna_long_press_stops():
                wake_screen()
                long_press(page.locator("#powerBtn"))
                time.sleep(1.5)
                assert panel()["knobs"][0]["volume"] == 0, panel()["knobs"][0]
                expect(page.locator("#powerLabel")).to_have_text("HOLD TO START")
            check("long press stops the sauna", sauna_long_press_stops)

            def knob_hold_starts_sauna():
                knob = page.locator(".knob").first
                box = knob.bounding_box()
                page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
                page.mouse.down(); time.sleep(4.2)          # past the 3 s when the red ring would start
                ring = page.locator(".knob .holdRing").first
                assert "filling" not in (ring.get_attribute("class") or ""), "red lock ring shown"
                page.mouse.up()
                time.sleep(1.5)
                assert panel()["knobs"][0]["volume"] > 0, panel()["knobs"][0]
                assert not panel()["locked"]
                long_press(knob)
                time.sleep(1.5)
                assert panel()["knobs"][0]["volume"] == 0, panel()["knobs"][0]
                expect(page.locator("#powerLabel")).to_have_text("HOLD TO START")
            check("holding the knob on a sauna starts / stops it like the icon (no red ring)", knob_hold_starts_sauna)

            def rename():
                knob = page.locator(".knob").first
                for _ in range(3):
                    knob.click()
                expect(page.locator(".menu .title")).to_have_text("MENU", timeout=5000)
                page.locator("#menuList li", has_text="Settings").click()
                page.locator("#menuList li", has_text="Name").click()
                expect(page.locator("#setupTitle")).to_have_text("Change names")  # a code for the iPhone
                page.locator("#screen").click()                                   # "scanned"
                expect(page.locator(".menu .title")).to_have_text("SETTINGS")     # the panel goes back to Settings
                expect(page.locator("#phone")).to_have_class("phone open")
                expect(phone.locator("#rname")).to_have_value("Sauna", timeout=10000)   # set up through the API, with its own name
                phone.locator("#rname").fill("Backyard Sauna")
                phone.get_by_role("button", name="Save").click()
                expect(phone.locator("#saved")).to_be_visible(timeout=10000)          # saved in place, no new screen
                expect(phone.locator("#rname")).to_have_value("Backyard Sauna")
                page.locator("#phoneClose").click()
                expect(page.locator("#menuList li", has_text="Name")).to_contain_text("Backyard Sauna", timeout=6000)
                page.locator("#menuList li", has_text="‹ Back").click()
                page.locator("#menuList li", has_text="‹ Back").click()
                # the screen's top line is where it is, which a new name doesn't change
                expect(page.locator("#room")).to_have_text("Sauna", timeout=6000)
            check("Settings → Name renames the sauna on the iPhone (the screen keeps its location)", rename)

            def rename_from_name_list():
                page.locator("#room").click()
                expect(page.locator(".menu .title")).to_have_text("KNOB TARGET")
                item = page.locator("#menuList li", has_text="Change name")
                expect(item).to_have_class(re.compile(r"\bsect\b"))       # its own section, under the names
                hl = page.locator("#menuList li.hl")
                assert hl.evaluate("e => getComputedStyle(e).outlineStyle") == "none", "highlight drawn with a line"
                item.click()
                expect(page.locator("#display")).not_to_have_class(re.compile(r"menu-mode"))
                expect(page.locator("#setupTitle")).to_have_text("Change names")  # a code for the iPhone
                page.locator("#screen").click()                                   # "scanned"
                expect(page.locator("#phone")).to_have_class("phone open")
                expect(phone.locator("#rname")).to_have_value("Backyard Sauna", timeout=10000)
                page.locator("#phoneClose").click()
            check("tapping the name → Change name (own section) renames on the iPhone; no outline", rename_from_name_list)

            def unscrew_opens_viewer():
                page.wait_for_function("() => !document.getElementById('phone').classList.contains('closing')", timeout=5000)   # the panel isn't still sliding back
                time.sleep(0.2)
                sc = page.locator(".screw").first
                turn = lambda: sc.evaluate("e => e.style.getPropertyValue('--turn')")   # noqa: E731
                sc.scroll_into_view_if_needed()    # measure where the click will be (it scrolls otherwise)
                box = sc.bounding_box()
                sc.click(); assert turn() == "-60deg", turn()
                sc.click(); assert turn() == "-120deg", turn()                  # the same turn each click
                assert sc.bounding_box() == box, "the screw itself must not move"
                assert page.url == BASE + "/local", page.url                   # two turns: still here
                sc.click()                                                     # third: turns, then the viewer
                page.wait_for_url("**/hardware/viewer.html", timeout=5000)
                page.locator("#back").click()                                  # the viewer links back
                page.wait_for_url(BASE + "/local", timeout=5000)
                page.go_back(); page.wait_for_url("**/hardware/viewer.html")
                page.go_back(); page.wait_for_url(BASE + "/local")             # browser Back works too
                expect(page.locator("#display")).to_be_attached()
                assert turn() == "", ("screws reset after coming back", turn())
                time.sleep(2)
            check("a screw turns 60° per click in place; the third opens the 3D viewer; Back and the viewer link return", unscrew_opens_viewer)

            def factory_reset():
                page.locator("#reset").click()
                expect(page.locator("#setupTitle")).to_have_text(re.compile(r"\.$"), timeout=10000)   # "Hello." in some language
                expect(page.locator("#status .s-head").first).to_have_text("Knob 1")
                expect(page.locator("#status .s-last").first).to_have_text("—")
            def brightness_settings():
                knob = page.locator(".knob").first
                for _ in range(3):
                    knob.click()
                expect(page.locator(".menu .title")).to_have_text("MENU", timeout=5000)
                page.locator("#menuList li", has_text="Settings").click()
                expect(page.locator(".menu .title"), "step 1").to_have_text("SETTINGS")
                expect(page.locator("#menuList")).to_contain_text("Dim Brightness")
                page.locator("#menuList li", has_text="Brightness").first.click()
                expect(page.locator("#adjustTitle")).to_have_text("BRIGHTNESS")
                knob.focus()
                for _ in range(4):
                    page.keyboard.press("ArrowDown")       # 100 → 80
                expect(page.locator("#adjustValue")).to_have_text("80%")
                knob.click()                                # push saves
                time.sleep(1.5)
                assert panel()["screen"]["brightness"] == 80, panel()["screen"]
                op = page.locator("#display").evaluate("e => getComputedStyle(e).opacity")
                assert abs(float(op) - 0.8) < 0.01, op
                expect(page.locator(".menu .title"), "step 2").to_have_text("SETTINGS")   # back to Settings, not the main screen
                page.locator("#menuList li", has_text="Dim Brightness").click()
                expect(page.locator("#adjustTitle")).to_have_text("DIM BRIGHTNESS")
                expect(page.locator("#adjustValue")).to_have_text("30%")   # 30 % by default
                page.keyboard.press("ArrowUp")              # 30 → 35
                expect(page.locator("#adjustValue")).to_have_text("35%")
                bar = page.locator("#adjustTrack").bounding_box()  # or tap the bar, like the level bar
                page.mouse.click(bar["x"] + bar["width"] * 0.6, bar["y"] + bar["height"] / 2)
                expect(page.locator("#adjustValue")).to_have_text("60%")
                expect(page.locator("#adjustTitle")).to_have_text("DIM BRIGHTNESS")   # tapping the bar doesn't save
                page.locator("#screen").click()             # tap saves too
                time.sleep(1.5)
                assert panel()["screen"]["dim"] == 60, panel()["screen"]
                page.locator("#menuList li", has_text="Temperature").click()
                expect(page.locator(".menu .title")).to_have_text("UNITS")
                page.locator("#menuList li", has_text="°F").click()
                expect(page.locator(".menu .title"), "step 3").to_have_text("SETTINGS")
                page.locator("#menuList li", has_text="Auto Update").click()
                expect(page.locator(".menu .title"), "step 4").to_have_text("SETTINGS")
                expect(page.locator("#menuList li", has_text="Auto Update")).to_contain_text("Off")
                time.sleep(1.5)
                assert panel()["auto_update"] is False, panel()
                page.locator("#menuList li", has_text="Auto Update").click()
                time.sleep(1.5)
                assert panel()["auto_update"] is True, panel()
                page.locator("#menuList li", has_text="Brightness").first.click()
                time.sleep(7)                               # idle on a setting: saved, back to SETTINGS
                expect(page.locator(".menu .title"), "step 5").to_have_text("SETTINGS")
                time.sleep(7)                               # idle on SETTINGS closes it
                post(f"/api/panels/{panel()['id']}/screen", {"brightness": 100, "dim": 5})
                time.sleep(2)
            check("Settings: Brightness, Dim Brightness, Temperature, Auto Update; every exit returns to Settings", brightness_settings)

            def menu_navigation():
                knob = page.locator(".knob").first
                title = page.locator(".menu .title")
                def clicks(n):
                    for _ in range(n):
                        knob.click()
                    time.sleep(0.6)                         # past the click gap
                clicks(3); expect(title).to_have_text("MENU")
                page.locator("#menuList li", has_text="Settings").click(); expect(title).to_have_text("SETTINGS")
                page.locator("#menuList li", has_text="Dim Brightness").click()
                expect(page.locator("#adjustTitle")).to_have_text("DIM BRIGHTNESS")
                clicks(3); expect(title).to_have_text("MENU")                  # three clicks: top, from anywhere
                page.locator("#menuList li", has_text="Settings").click()
                page.locator("#menuList li", has_text="Temperature").click(); expect(title).to_have_text("UNITS")
                clicks(2); expect(title).to_have_text("SETTINGS")              # double click = back, like the iPod's MENU
                clicks(2); expect(title).to_have_text("MENU")
                page.locator("#menuList li", has_text="Devices").click(); expect(title).to_have_text("DEVICES")
                page.locator("#menuList li", has_text="‹ Back").click(); expect(title).to_have_text("MENU")
                page.locator("#menuList li", has_text="‹ Back").click()
                expect(page.locator("#display")).not_to_have_class(re.compile(r"menu-mode"))
            check("three clicks = MENU from anywhere; double click / ‹ Back = up one level; ‹ Back at the top closes", menu_navigation)

            def dims_to_5():
                page.locator("#screen").click()
                expect(page.locator("#display")).to_have_class(re.compile(r"\boff\b"), timeout=12000)
                time.sleep(0.6)
                op = page.locator("#display").evaluate("e => getComputedStyle(e).opacity")
                want = panel()["screen"]["dim"] / 100                    # the panel's Dim Brightness (30 % by default)
                assert abs(float(op) - want) < 0.01, (op, want)
                page.mouse.move(5, 5)
                box = page.locator("#screen").bounding_box()
                page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)   # the cursor onto the screen
                expect(page.locator("#display")).not_to_have_class(re.compile(r"\boff\b"), timeout=3000)
            check("an idle screen dims to Dim Brightness, not black; the cursor onto the screen wakes it", dims_to_5)

            check("factory reset clears the panel and the status lines", factory_reset)

            check("no JavaScript errors", lambda: (_ for _ in ()).throw(AssertionError(errors)) if errors else None)
            browser.close()
    finally:
        server.terminate()
    failed = [n for n, e in results if e]
    print(f"\n{len(results) - len(failed)} passed, {len(failed)} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(headed="--headed" in sys.argv))

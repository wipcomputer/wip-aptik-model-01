"""Click-through test of the web demo (tools/build_web_demo.py): the panel's
pages served as plain static files, with the virtual home (wallvol/web/
virtual.js) standing in for the server.

Builds into a temporary folder, serves it on port 8097 (WALLVOL_WEB_DEMO_PORT)
with Python's http.server, and clicks through it in a headless browser:
a fresh panel with every demo device plugged in, the "run it at home" prompt,
setup finding them all, unplugging one so the scan drops it, plugging it back,
them, the knob, unplugging (OFFLINE), the sauna, Start over, the 3D viewer,
and that no /api request ever leaves the page.

  python tests/web_demo_test.py            # add --headed to watch; WALLVOL_E2E_BROWSER=webkit for Safari's engine
"""

import functools
import http.server
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
PORT = int(os.environ.get("WALLVOL_WEB_DEMO_PORT", "8097"))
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
        msg = (str(e) or repr(e)).splitlines()
        if _page:
            try:
                _page.screenshot(path=f"{tempfile.gettempdir()}/web-demo-fail-{len(results)}.png")
            except Exception:
                pass
        print(f"  ✗ {name}: {msg[0][:200]} | {' '.join(l.strip() for l in msg[1:4])[:300]}")


def serve(folder):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Quiet, directory=folder)
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def main():
    out = tempfile.mkdtemp() + "/web-demo"
    subprocess.run([sys.executable, str(ROOT / "tools/build_web_demo.py"), "--out", out], check=True, stdout=subprocess.DEVNULL)
    httpd = serve(out)
    with sync_playwright() as pw:
        browser = getattr(pw, os.environ.get("WALLVOL_E2E_BROWSER", "chromium")).launch(headless="--headed" not in sys.argv)
        ctx = browser.new_context(viewport={"width": 1500, "height": 1300})
        if os.environ.get("WALLVOL_E2E_BROWSER", "chromium") == "chromium":
            ctx.grant_permissions(["clipboard-read", "clipboard-write"])
        page = ctx.new_page()
        global _page
        _page = page
        page.on("dialog", lambda d: d.accept())
        errors, api_requests = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: api_requests.append(r.url) if "/api/" in r.url else None)
        page.goto(BASE + "/")
        phone = page.frame_locator("#phoneFrame")
        home = lambda expr: page.evaluate(f"() => {{ const h = window.WallvolVirtualHome; return {expr}; }}")
        knob = page.locator(".knob").first

        card = lambda did: page.locator(f".ddev[data-id='{did}']")

        print("A new visitor")
        def fresh():
            expect(page.locator(".caption")).to_have_text("Aptik, Model 1")
            expect(page.locator("#heroKind")).to_have_text("The missing control knob.")      # the typing is stubbed, off
            expect(page.locator("#heroKind")).to_have_attribute("aria-label", "The missing control knob.")   # where it ends
            expect(page.locator("#heroSub")).to_have_count(0)                   # the copy's two blocks replace it
            expect(page.locator("#heroWhat b")).to_have_text("One knob. One speaker.")   # bold, then the sentence on its line
            expect(page.locator("#heroWhat p")).to_have_text(['One knob. One speaker. Hear the volume, see the knob, "reach out and touch me." '
                                                              'It turns, it feels considered*, and the thing you expect changes.'])
            expect(page.locator("#heroWhat")).not_to_contain_text("Point Aptik")             # removed (Parker)
            expect(page.locator("#heroWhat em")).to_have_text("considered*")       # the asterisk is on purpose, no footnote
            expect(page.locator("#yours b")).to_have_text("Make it yours.")
            expect(page.locator("#yours p").first).to_have_text("Make it yours. Every design file and line of code is open. Have a CNC shop "
                                                                "mill you a titanium faceplate and matching knob. Ask your AI to change the font or add a new "
                                                                "device we haven't thought of. Use it, change it, share it.")
            expect(page.locator("#yours")).to_contain_text("The Work In Progress Computer ecosystem is open source… and easy to make yours.")
            expect(page.locator("#toHome")).to_contain_text("Use virtual panel with your real devices")
            expect(page.locator("#setupTitle")).to_have_text(re.compile(r"\.$"), timeout=5000)   # "Hello." in some language
            expect(page.locator(".ddev")).to_have_count(8)
            expect(page.locator(".ddev .pico")).to_have_count(8)            # each with the phone's icon for it
            expect(page.locator(".ddev.off")).to_have_count(0)
            expect(card("demo-den")).to_contain_text("not set up")
            expect(card("demo-den")).to_contain_text("HomePod")
        check("opens factory fresh: SET UP, 8 demo devices, all plugged in", fresh)

        def hello_rotates():
            t = page.locator("#setupTitle")
            first = t.inner_text()
            expect(t).not_to_have_text(first, timeout=12000)                 # the next language comes round
            expect(t).to_have_text(re.compile(r"\.$"))
        check("the setup screen says hello, one language after another", hello_rotates)

        def boot_and_dim():
            expect(page.locator("#boot")).to_have_count(0, timeout=8000)          # the boot sprite plays, then goes
            page.evaluate("document.getElementById('display').classList.add('qr-dim')")   # as if 10 s had passed
            box = page.locator("#screen").bounding_box()
            page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
            expect(page.locator("#display")).not_to_have_class(re.compile(r"\bqr-dim\b"), timeout=2000)   # moving onto the screen
            page.evaluate("document.getElementById('display').classList.add('qr-dim')")
            kb = knob.bounding_box()
            page.mouse.move(kb["x"] + kb["width"] / 2, kb["y"] + kb["height"] / 2)
            page.mouse.down(); page.mouse.up()
            expect(page.locator("#display")).not_to_have_class(re.compile(r"\bqr-dim\b"), timeout=2000)   # touching the knob
        check("boot sequence on load; the dimmed setup code wakes on the screen or the knob", boot_and_dim)

        def triple_click_on_setup_code():
            """Three clicks open the MENU even on a new panel's setup code; ‹ Back goes back to it."""
            expect(page.locator("#display")).to_have_class(re.compile(r"\bsetup-mode\b"), timeout=5000)
            knob = page.locator(".knob").first
            for _ in range(3):
                knob.click()
            expect(page.locator(".menu .title")).to_have_text("MENU", timeout=5000)
            expect(page.locator("#display")).to_have_class(re.compile(r"\bmenu-mode\b"))
            page.locator("#menuList li", has_text="Settings").click()
            labels = page.locator("#menuList li .label").all_inner_texts()
            assert not any(l.startswith("Lock panel") for l in labels), labels       # nothing to lock before setup
            page.locator("#menuList li", has_text="‹ Back").click()
            page.locator("#menuList li", has_text="‹ Back").click()
            expect(page.locator("#display")).to_have_class(re.compile(r"\bsetup-mode\b"), timeout=5000)   # the code again
            knob.click(); time.sleep(0.8)                                            # one click: still sets up this knob
            expect(page.locator("#display")).not_to_have_class(re.compile(r"\bmenu-mode\b"))
        check("three clicks open the MENU even on the setup code; one click still sets up the knob", triple_click_on_setup_code)

        def site_frame_and_tip():
            expect(page.locator(".site-header")).to_contain_text("WORK IN PROGRESS")
            expect(page.locator(".site-footer")).to_contain_text("WIP Computer, Inc.")
            expect(page.locator(".site-header__gh")).to_have_attribute("href", "https://github.com/wipcomputer/wip-aptik-model-01")
            expect(page.locator("#qrHint")).not_to_have_class(re.compile(r"\bin\b"))   # not yet: fades up on scroll
            page.mouse.move(5, 300)                                    # not over the knob: a wheel there turns it
            # it fades up once "Make it yours" passes under the header, and away when it comes back down
            header = page.locator(".site-header").bounding_box()["height"]
            yours_y = lambda: page.locator("#yours").bounding_box()["y"]
            page.mouse.wheel(0, yours_y() - header - 60)               # Make it yours still just below the header
            time.sleep(0.6)
            assert yours_y() > header, (yours_y(), header)
            expect(page.locator("#qrHint")).not_to_have_class(re.compile(r"\bin\b"), timeout=1000)
            page.mouse.wheel(0, 120)                                   # now it has crossed
            expect(page.locator("#qrHint")).to_have_class(re.compile(r"\bin\b"), timeout=3000)
            page.mouse.wheel(0, -120)                                  # back down below the header: gone
            expect(page.locator("#qrHint")).not_to_have_class(re.compile(r"\bin\b"), timeout=3000)
            page.mouse.wheel(0, -5000)
            expect(page.locator("#qrHint")).to_contain_text("Click the QR code to simulate scanning it with your phone")
            hint, plate = page.locator("#qrHint").bounding_box(), page.locator("#plate").bounding_box()
            assert abs((hint["x"] + hint["width"] / 2) - (plate["x"] + plate["width"] / 2)) < 4, (hint, plate)   # centred over the panel
        check("wip.computer's header (GitHub link) and footer; the QR hint centred above the panel", site_frame_and_tip)

        def plugins_tab():
            # two rows: the demo under the panel, then what Aptik is
            assert page.locator("#tabsDemo button").all_inner_texts() == ["Virtual Aptik", "Virtual Devices", "Real-time Log", "Build of Materials"]
            assert page.locator("#tabsAbout button").all_inner_texts() == ["Works With", "UI/UX Considerations", "Run at home"]
            expect(page.locator("#paneAptik")).to_be_visible()                   # opens on the panel
            expect(page.locator("#panePlugins")).to_be_visible()                 # and Works With below
            page.locator("#tabPlugins").click()
            expect(page.locator(".pcard")).to_have_count(6, timeout=5000)        # plugins.json, built from the drivers
            expect(page.locator(".pcard[data-id='traeger'] b")).to_have_text("Traeger")
            # a link in a line of text looks like wip.computer's: the accent blue, a thin line under, no underline
            style = page.evaluate("""() => { const a = [...document.querySelectorAll('#panePlugins a')].find(a => a.textContent === 'CONTRIBUTING.md');
                                             const c = getComputedStyle(a); return [c.color, c.borderBottomStyle, c.borderBottomWidth, c.textDecorationLine]; }""")
            assert style == ["rgb(0, 51, 255)", "solid", "1px", "none"], style
        check("tabs in order; Plugins lists the drivers from the static plugins.json", plugins_tab)

        def parts_tab():
            """Parts follows the knob count: 1 knob → a 2-gang plate, 2 knobs → 3-gang; printed parts link their 3D files."""
            page.locator("#tabParts").click()
            expect(page.locator("#partsLede")).to_have_text("Everything to build this panel: one knob and a screen. (Please note, the 3D print files, BOM, suppliers, and build guides are WIP and not finalized.)", timeout=5000)
            expect(page.locator(".partgroup h4")).to_have_text(["To print or mill", "To purchase"])
            expect(page.locator("#partsList li", has_text="Knob: face")).to_contain_text("1×")
            expect(page.locator("#partsList li", has_text="Decora wall plate, 2-gang")).to_have_count(1)
            expect(page.locator("#partsList li", has_text='#6-32 × 1" screws, strap to box')).to_contain_text("2×")   # the screws too
            expect(page.locator("#partsList li", has_text="Wall plate screws")).to_contain_text("4×")
            face = page.locator("#partsList li", has_text="Knob: face").locator("a")
            expect(face).to_have_text("View in 3D")
            expect(face).to_have_attribute("href", "hardware/viewer.html?knobs=1&show=knob1-face")   # only that part on
            expect(page.locator("#parts3d")).to_have_attribute("href", "hardware/viewer.html?knobs=1")
            page.locator("#tabAptik").click()                                    # + / − are on the panel
            page.locator("#knobAdd").click()
            expect(page.locator("#partsLede")).to_contain_text("this panel: two knobs and a screen", timeout=5000)
            expect(page.locator("#partsList li", has_text="Knob: face")).to_contain_text("2×")
            expect(page.locator("#parts3d")).to_have_attribute("href", "hardware/viewer.html?knobs=2")
            page.locator("#knobRemove").click()
            expect(page.locator(".knob")).to_have_count(1, timeout=5000)
            page.locator(".tab.add").click()                                      # a second panel: its parts too
            expect(page.locator("#partsLede")).to_contain_text("your two panels: two knobs and two screens", timeout=5000)
            expect(page.locator("#partsList li", has_text="Decora wall plate, 2-gang")).to_contain_text("2×")
            page.locator("#tabs #remove").click()
            expect(page.locator("#partsLede")).to_contain_text("this panel: one knob and a screen", timeout=5000)
        check("Parts: what to print and get for every panel, following + / − and + Add panel, with 3D files and the viewer", parts_tab)

        def try_the_demo():
            page.locator("#tryIt").click()
            time.sleep(1.2)                                          # smooth scroll
            top = page.locator("#qrHint").bounding_box()["y"]
            header = page.locator(".site-header").bounding_box()["height"]
            assert header + 10 <= top <= header + 40, (top, header)  # the QR hint just under the header, the panel below
            expect(page.locator("#qrHint")).to_have_class(re.compile(r"\bin\b"))   # and it has faded up
            page.evaluate("scrollTo(0, 0)")
        check("Try the demo scrolls the QR hint and panel up to just under the header", try_the_demo)

        def run_at_home():
            sec = page.locator("#athome")
            expect(page.locator("#paneHome")).to_be_hidden()
            page.locator("#toHome").click()                      # the hero's link opens its tab
            expect(page.locator("#paneHome")).to_be_visible()
            expect(sec).to_contain_text("Run it on your home network")
            expect(sec).to_contain_text("./run.sh")
            prompt = page.locator("#agentPrompt").text_content()
            assert "github.com/wipcomputer/wip-aptik-model-01" in prompt and "Wait for my OK" in prompt, prompt
            page.locator("#copyPrompt").click()
            time.sleep(0.3)
            if os.environ.get("WALLVOL_E2E_BROWSER", "chromium") == "chromium":
                got = page.evaluate("() => navigator.clipboard.readText()")
                assert got.strip() == prompt.strip(), got
            else:   # WebKit's headless clipboard can't be read back: it either copied (shows Copied) or selected the text
                copied = page.locator("#copied").is_visible()
                sel = page.evaluate("() => getSelection().toString()")
                assert copied or sel.strip() == prompt.strip(), (copied, sel)
        check("'Run it on your home network': the agent prompt, and Copy copies exactly what's shown", run_at_home)

        print("Setup like a buyer")
        def all_on_network():
            page.locator("#screen").click()
            expect(page.locator("#phone")).to_have_class("phone open")
            phone.get_by_role("button", name="Join Network").click()
            expect(phone.locator(".item", has_text="· demo")).to_have_count(8, timeout=10000)
            expect(phone.locator("#added")).to_have_count(0)                 # no note yet (it once said "[object PointerEvent]")
            expect(page.locator("#qrHint")).to_be_hidden(timeout=2000)       # the hint goes away while the phone is open
            expect(phone.locator("#plugDemo")).to_have_count(0)             # nothing left to plug in
            expect(phone.locator("#addMatter")).to_have_count(0)         # no codes or logins on a public page
            expect(phone.locator("#addHuum")).to_have_count(0)
        check("setup finds all 8 demo devices on the network; no codes or logins asked", all_on_network)

        def set_up_den():
            item = phone.locator(".item", has_text="Den")
            expect(item).to_contain_text("HomePod · demo")
            item.click()
            expect(phone.locator("#pw")).to_have_count(0)
            tabs_y = page.locator("#tabsDemo").bounding_box()["y"]
            phone.get_by_role("button", name="Install on Aptik").click()
            expect(phone.locator("#added")).to_contain_text("Den installed on Aptik", timeout=5000)   # back on the list
            expect(phone.locator(".section").first).to_have_text("Wall Panel 1 · Default Knob Target")
            expect(page.locator("#room")).to_have_text("Den", timeout=5000)
            phone.get_by_role("button", name="Done").click()
            expect(page.locator("#phone")).not_to_have_class(re.compile(r"\bopen\b"), timeout=6000)
            for intro in ("#heroCtas", "#heroWhat", "#yours"):                  # the intro is done once a device is set up
                expect(page.locator(intro)).to_be_hidden()
            moved = page.locator("#tabsDemo").bounding_box()["y"] - tabs_y
            assert abs(moved) < 4, f"the page jumped {moved}px when the intro went away"
        check("pick Den: set up on the knob, no password asked; the intro goes away", set_up_den)

        def knob_turns_it():
            before = home("h.s.dev['demo-den'].level")
            knob.click(); time.sleep(0.3)               # wake
            knob.focus()
            for _ in range(3):
                page.keyboard.press("ArrowUp")
            time.sleep(1.3)
            after = home("h.s.dev['demo-den'].level")
            assert after > before, (before, after)
            expect(card("demo-den").locator(".v")).to_contain_text(f"{round(after)}%")
        check("turning the knob changes the demo HomePod, and its card shows it", knob_turns_it)

        def lock_and_unlock_code():
            built = Path(out, "index.html").read_text()
            assert "api('/unlock-code')" in built and "unlock.html-code" not in built
            for _ in range(3):
                knob.click()
            expect(page.locator(".menu .title")).to_have_text("MENU", timeout=5000)
            page.locator("#menuList li", has_text="Settings").click()
            page.locator("#menuList li", has_text="Lock panel").click()
            expect(page.locator(".code .title")).to_have_text("SET CODE", timeout=5000)
            for d in "1234":
                page.locator("#codeKeys button", has_text=re.compile(f"^{d}$")).click()
            expect(page.locator(".code .title")).to_have_text("CONFIRM CODE", timeout=5000)
            for d in "1234":
                page.locator("#codeKeys button", has_text=re.compile(f"^{d}$")).click()
            expect(page.locator("#display")).to_have_class(re.compile(r"\blocked\b"), timeout=5000)
            knob.click()
            expect(page.locator(".code .title")).to_have_text("ENTER CODE", timeout=5000)
            for d in "1234":
                page.locator("#codeKeys button", has_text=re.compile(f"^{d}$")).click()
            expect(page.locator("#display")).not_to_have_class(re.compile(r"\blocked\b"), timeout=5000)
            assert page.evaluate("() => state.locked") is False
        check("locking sets a PIN and entering it unlocks via /unlock-code", lock_and_unlock_code)

        def unplug_and_back():
            page.locator("#tabDevices").click()                 # the demo devices' tab
            card("demo-den").locator(".plug").uncheck()
            expect(page.locator("#display")).to_have_class(re.compile(r"\boffline\b"), timeout=4000)
            expect(card("demo-den")).to_have_class(re.compile(r"\boff\b"))
            card("demo-den").locator(".plug").check()
            page.locator("#tabAptik").click()                    # back to the panel
            expect(page.locator("#display")).not_to_have_class(re.compile(r"\boffline\b"), timeout=5000)
        check("unplugging it shows OFFLINE on the panel; plugging it back reconnects at once", unplug_and_back)

        def plug_all_from_setup():
            page.locator("#tabDevices").click()
            card("demo-kitchen").locator(".plug").uncheck()        # take one off the network
            page.locator("#tabAptik").click()
            for _ in range(3):
                knob.click()
            expect(page.locator(".menu .title")).to_have_text("MENU", timeout=5000)
            page.locator("#menuList li", has_text="Devices").click()
            page.locator("#menuList li", has_text="Add device").click()
            expect(page.locator("#setupTitle")).to_have_text("Add Device", timeout=5000)
            page.locator("#screen").click()
            expect(phone.locator("#plugDemo")).to_be_visible(timeout=10000)
            expect(phone.locator(".item", has_text="HomePod mini")).to_have_count(0)   # Kitchen is unplugged
            phone.locator("#plugDemo").click()
            expect(phone.locator(".item", has_text="HomePod mini")).to_have_count(1, timeout=10000)
            expect(phone.locator(".item", has_text="Sauna")).to_contain_text("HUUM sauna · demo", timeout=10000)
            expect(phone.locator("#plugDemo")).to_have_count(0)
            expect(page.locator(".ddev.off")).to_have_count(0, timeout=3000)
            phone.locator(".item", has_text="Sauna").click()
            phone.get_by_role("button", name="Install on Aptik").click()          # installs; Den stays the default
            expect(phone.locator("#added")).to_contain_text("Sauna installed on Aptik", timeout=8000)
            expect(page.locator("#room")).to_have_text("Den")
            phone.get_by_role("button", name="Done").click()
            expect(page.locator("#phone")).not_to_have_class(re.compile(r"\bopen\b"), timeout=6000)
            for _ in range(3):
                knob.click()                                                    # the panel's own menu switches it
            page.locator("#menuList li", has_text="Devices").click()
            page.locator("#menuList li", has_text="Sauna").click()
            expect(page.locator("#room")).to_have_text("Sauna", timeout=8000)
        check("unplug Kitchen: it leaves the scan; 'Plug in the demo devices' brings it back; set up the sauna", plug_all_from_setup)

        def sauna_starts():
            # the phone just closed: let the panel finish sliding back before aiming at its button
            page.wait_for_function("() => !document.getElementById('phone').classList.contains('closing')", timeout=5000)
            time.sleep(0.2)
            if "off" in (page.locator("#display").get_attribute("class") or "").split():
                page.locator("#screen").click()                  # wake it (a tap on an awake screen dims it)
            box = page.locator("#powerBtn").bounding_box()
            page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
            page.mouse.down(); time.sleep(2.9); page.mouse.up()
            expect(card("demo-sauna").locator(".v")).to_contain_text("Heating", timeout=5000)
            expect(page.locator("#powerLabel")).to_have_text(re.compile(r"^[23]:\d\d:\d\d$"), timeout=8000)
        check("hold to start: the demo sauna heats and the timer runs", sauna_starts)

        def reload_keeps_home():
            page.reload()
            expect(page.locator("#boot")).to_have_count(0, timeout=2000)          # a set-up panel doesn't boot again
            expect(page.locator("#display")).not_to_have_class(re.compile(r"\boff\b"))   # it loads bright and on
            expect(page.locator("#room")).to_have_text("Sauna", timeout=5000)
            assert home("h.s.dev['demo-sauna'].level") > 0
            expect(page.locator(".ddev.off")).to_have_count(0)
        check("a reload keeps the home and what's plugged in (browser storage), with no boot, lit", reload_keeps_home)

        def phone_keeps_it_lit():
            if "off" in (page.locator("#display").get_attribute("class") or "").split():
                page.locator("#screen").click()                  # wake it
            page.locator("#room").click()
            page.locator("#menuList li", has_text="Change names").click()
            page.locator("#screen").click()                      # "scanned": the phone opens
            expect(page.locator("#phone")).to_have_class(re.compile(r"\bopen\b"), timeout=5000)
            time.sleep(7)                                        # past the 6 s idle
            expect(page.locator("#display")).not_to_have_class(re.compile(r"\boff\b"))   # editing on the iPhone: still lit
            page.locator("#phoneClose").click()
            expect(page.locator("#phone")).not_to_have_class(re.compile(r"\bopen\b"), timeout=6000)
        check("while the iPhone is open the screen doesn't dim", phone_keeps_it_lit)

        def sauna_shortcut():
            r = page.evaluate("() => fetch('/api/panels/panel-1/setup/account', {method: 'POST', body: '{}'}).then(r => r.status)")
            assert r == 400, r
        check("no account sign-in on the web (the route refuses)", sauna_shortcut)

        def second_knob_setup():
            page.locator("#knobAdd").click()                       # the + on the knob insert's corner
            knob2 = page.locator(".knob").nth(1)
            knob2.click()                                            # focus knob 2: it has no device
            expect(page.locator("#setupTitle")).to_have_text("Add Device", timeout=5000)
            expect(page.locator("#setupKnob")).to_have_text("KNOB 2")
            knob2.click(); time.sleep(1)                             # a push must not pick a device for it
            expect(page.locator("#setupTitle")).to_have_text("Add Device")
            assert page.evaluate("() => !state.knobs[1].speaker"), "a push assigned a device"
            page.locator("#screen").click()                          # the code opens setup for knob 2
            expect(page.locator("#phone")).to_have_class(re.compile(r"\bopen\b"), timeout=5000)
            assert "knob=1" in page.locator("#phoneFrame").get_attribute("src"), page.locator("#phoneFrame").get_attribute("src")
            phone.locator(".item", has_text="Den").first.click()     # already on knob 1: fine on knob 2 too
            phone.get_by_role("button", name="Save").click()
            expect(page.locator("#display")).not_to_have_class(re.compile(r"\bsetup-mode\b"), timeout=8000)
            assert page.evaluate("() => state.knobs[1].speaker && state.knobs[1].speaker.location") == "Den"
            phone.get_by_role("button", name="Done").click()
            expect(page.locator("#phone")).not_to_have_class(re.compile(r"\bopen\b"), timeout=6000)
            page.locator("#knobRemove").click()
            expect(page.locator(".knob")).to_have_count(1, timeout=5000)
        check("a second knob shows Add Device until set up; its code sets up knob 2, even with a device already used", second_knob_setup)

        def all_installed_link():
            for _ in range(3):
                knob.click()
            expect(page.locator(".menu .title")).to_have_text("MENU", timeout=5000)
            page.locator("#menuList li", has_text="Devices").click()
            page.locator("#menuList li", has_text="Add device").click()
            page.locator("#screen").click()
            # the phone reloads for this knob's Add Device (the list it had open was knob 2's): wait for that page
            page.wait_for_function("() => { const w = document.getElementById('phoneFrame').contentWindow; "
                                   "return w.location.href.includes('mode=add') && w.document.readyState === 'complete'; }", timeout=10000)
            expect(phone.locator("h1")).to_have_text("Your devices", timeout=10000)
            todo = phone.locator(".section", has_text="not installed on Aptik").locator("+ .list .item[data-i]")
            for _ in range(10):                                      # install every device left on the network
                if not todo.count():
                    break
                left = todo.count()
                todo.first.click()
                phone.get_by_role("button", name="Install on Aptik").click()
                expect(phone.locator("#added")).to_contain_text("installed on Aptik", timeout=8000)
                expect(todo).to_have_count(left - 1, timeout=8000)
            expect(page.locator("#room")).to_have_text("Sauna")      # installing never changes the default
            note = phone.locator("#nothing")
            expect(note).to_have_text("Every demo device is installed. To use your own speakers, install the virtual panel →")
            note.locator("a").click()                                # like the hero's link: closes the phone, opens Run at home
            expect(page.locator("#phone")).not_to_have_class(re.compile(r"\bopen\b"), timeout=6000)
            expect(page.locator("#paneHome")).to_be_visible()
            page.wait_for_function("() => !document.getElementById('phone').classList.contains('closing')", timeout=5000)
            page.evaluate("() => scrollTo(0, 0)")
            page.locator("#plate").scroll_into_view_if_needed()
        check("with every demo device installed, the note's link closes the phone and opens Run at home", all_installed_link)

        def other_panels_peek():
            expect(page.locator(".peek")).to_have_count(0)
            page.locator(".tab.add").click()
            expect(page.locator(".peek")).to_have_count(1, timeout=5000)      # the first panel peeks out behind
            expect(page.locator("#tabs .tab.on .pname")).to_have_text("Wall Panel 2")
            bx = page.locator(".peek").bounding_box()
            page.mouse.click(bx["x"] + bx["width"] - 6, bx["y"] + bx["height"] / 2)
            expect(page.locator("#tabs .tab.on .pname")).not_to_have_text("Wall Panel 2", timeout=5000)   # switched to it
            expect(page.locator("#room")).to_have_text("Sauna", timeout=5000)
        check("with two panels the other peeks out behind; clicking it switches to it", other_panels_peek)

        def remove_panel_pill():
            page.locator("#tabs .tab", has_text="Wall Panel 2").click()                 # the empty one
            expect(page.locator("#tabs #remove")).to_have_text("− Remove Wall Panel 2", timeout=5000)   # beside + Add panel, names the panel
            page.locator("#tabs #remove").click()                                  # the confirm is accepted
            expect(page.locator("#tabs .tab:not(.add):not(.act)")).to_have_count(1, timeout=5000)   # panel pills only
            expect(page.locator(".peek")).to_have_count(0)
            expect(page.locator("#tabs #remove")).to_have_count(0)                 # never for the only panel
        check("'− Remove panel' sits beside + Add panel and removes the panel shown", remove_panel_pill)

        def start_over():
            page.locator("#tabLog").click()                       # Factory reset sits under the chip log
            page.locator("#startOver").click()
            expect(page.locator("#boot")).to_be_visible(timeout=3000)               # it reboots: the boot sequence again
            expect(page.locator("#boot")).to_have_count(0, timeout=8000)
            expect(page.locator("#setupTitle")).to_have_text(re.compile(r"\.$"), timeout=5000)   # "Hello." in some language
            expect(page.locator(".ddev.off")).to_have_count(0, timeout=3000)
            expect(card("demo-sauna")).to_contain_text("not set up")
            expect(page.locator("#yours")).to_be_visible(timeout=5000)           # the intro is back
        check("Start over: SET UP, every demo device plugged in and not set up again, the intro back", start_over)

        def viewer():
            r = page.request.get(BASE + "/hardware/viewer.html")
            assert r.ok, r.status
            assert page.request.get(BASE + "/hardware/models/parts.json").ok
            viewer_failed = []
            on_failed = lambda req: viewer_failed.append(f"{req.failure} {req.url}")
            page.on("requestfailed", on_failed)
            try:
                page.goto(BASE + "/hardware/viewer.html?knobs=1", wait_until="networkidle")
                expect(page.locator("#parts li")).to_have_count(26, timeout=15000)
                expect(page.locator("#err")).to_be_hidden()
                page.wait_for_timeout(500)
            finally:
                page.remove_listener("requestfailed", on_failed)
            assert not viewer_failed, f"viewer requestfailed: {viewer_failed[:10]}"
        check("the 3D parts viewer and its models load without failed requests", viewer)

        check("no /api request left the page", lambda: (_ for _ in ()).throw(AssertionError(api_requests[:3])) if api_requests else None)
        check("no JavaScript errors", lambda: (_ for _ in ()).throw(AssertionError(errors)) if errors else None)
        browser.close()
    httpd.shutdown()
    failed = [n for n, e in results if e]
    print(f"\n{len(results) - len(failed)} passed, {len(failed)} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

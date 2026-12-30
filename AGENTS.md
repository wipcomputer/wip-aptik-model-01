# Instructions for AI assistants

This repo is a Decora wall panel (1-3 knobs plus a screen) that controls
devices around the house: per-speaker volume for AirPlay speakers (Sonos,
HomePod, Syng) while someone else is AirPlaying, plus Matter plugs and
dimmers, a HUUM sauna and a Traeger grill. If the user asks you to run the
demo or the panel prototype, follow these steps. Start in the repo root.

## Run the panel prototype

1. **Check the network.** The computer must be on the same local network as the
   speakers and Matter devices (HUUM and Traeger go through their clouds).
   It needs [uv](https://docs.astral.sh/uv/) (`brew install uv`; uv fetches Python
   3.11+ if missing). Matter needs Node.js (the bridge in `wallvol/matter/`).
2. **Install and start** (from the repo root):
   ```sh
   ./run.sh            # uv run: first run creates .venv from uv.lock; settings live in ./
   ```
   Run it in the background and open http://127.0.0.1:8080/local, the real
   thing on this network (on macOS: `open http://127.0.0.1:8080/local`; `/`
   goes there too). http://127.0.0.1:8080/web/ is the web demo, the same
   pages in the browser with demo devices only. Add `--lan` if the user wants to do setup
   from their real iPhone by scanning the code on the panel's screen.
   If `wallvol` is installed instead (`uv tool install .`), run `wallvol`; its
   settings live in `~/.wallvol/`.
3. **Setup.** A new panel says "Hello." (in many languages, one after another)
   over a setup code. Tell the user to click the
   code: a phone frame opens with the setup flow (Wi-Fi, then a device from a
   live scan, a Matter pairing code, or a HUUM / Traeger sign-in). Demo devices
   (virtual speakers, sauna, grill, lights) start unplugged at /local: plug them in
   under the "Virtual Devices" tab, or with "Plug in the demo devices" in setup, and
   the scan finds them (in the web demo they start plugged in). Logins and pairing codes are typed there,
   never into the chat. Triple-clicking the knob opens the MENU: Devices (switch
   or add) and Settings. "+ Add panel" simulates another panel; devices set up
   on any panel sync to all panels, and each knob keeps its own device. The
   AirPlay password is saved for the whole home after the first HomePod. "Reset {panel}" (a pill under the panel) resets only
   that panel; "Factory reset virtual Aptik" under the Real-time Log (or `wallvol reset`) erases
   everything, including pairing keys and the saved password.
4. **HomePods with an AirPlay password** ask for it in setup. The password is
   used once to pair for real. Wrong passwords make the HomePod refuse pairing
   for longer each time, so ask the user to double-check it, and never retry
   in a loop. Speaker & TV Access must be "Anyone on the Same Network" (Home
   app → Home Settings → Speakers & TV).
5. **Check it.** The API needs the per-launch token the server writes to
   `credentials/api-token` (in `~/.wallvol/` when installed as a tool):
   ```sh
   T="X-Wallvol-Token: $(cat credentials/api-token)"
   curl -s -H "$T" localhost:8080/api/panels              # each panel's knobs and devices
   curl -s -H "$T" localhost:8080/api/panels/panel-1/log  # that panel's chip log
   ```
   `/api/panels` lists each panel with its `knobs` (each: device, `connected`,
   `volume`, `error`) and its `devices`. Report anything that didn't connect,
   with the error. Never print the token into the chat or a commit.

Other commands: `wallvol discover` (scan and save speakers), `wallvol reset`
(start over: erases all panels and pairing keys), `--port` to use a port other than 8080.

## Rules

- `config.json`, `credentials/` and `matter/` (the Matter fabric keys) in the repo folder or `~/.wallvol/` are private and gitignored; never `git add` them (an earlier `git add -A` committed `matter/`). Never commit them,
  print a password back, or paste credential file contents.
- Changing a volume is audible in someone's home, and a sauna or grill is a
  heater. Before sending any change to a real device yourself, tell the user,
  and prefer small or reversible changes. Never start or stop a grill.
- A volume command reporting success doesn't prove the speaker changed (see
  "false successes" in docs/FINDINGS.md). When it matters, ask the user to
  confirm by ear.

## Working on the code

- Edit on a branch in a git worktree, never directly in the main checkout. Worktrees
  go in `.worktrees/<branch>` inside the repo folder (ignored by git), e.g.
  `git worktree add .worktrees/knob-hover -b knob-hover`, not in sibling folders
  next to the repo (Parker, 2026-10-14). The main checkout stays on main
  (Parker browses it and adds files there). Use one working branch at a time
  for all current work, not a branch per request. Setting up a worktree:
  `uv sync` (its own `.venv`; never symlink the main one, `uv run` would
  re-point it), then from `.worktrees/<branch>/wallvol/matter`:
  `ln -s ../../../../wallvol/matter/node_modules node_modules`. Remove that
  symlink before `git worktree remove`.
- Drivers live in `wallvol/drivers/`, one per brand, all implementing
  `wallvol/drivers/base.py`. See CONTRIBUTING.md to add a brand.
- The panel's behaviour (detents, wake, mute, lock, menus, Settings, idle) is in
  `wallvol/web/index.html`, and the setup flow is `wallvol/web/setup.html`.
  Together they're the spec the ESP32 firmware and iOS app will follow.
- `wallvol/server.py` plays the chip's role. Its log lines are ESP-IDF style;
  mark anything the prototype can't really do with `sim=True`.
- **Firmware parity is deferred for now** (Parker, 2026-10-13: features are
  changing fast). Don't port each demo change to `firmware/main/`; instead add
  it to "Firmware to-do" in docs/STATUS.md. The plan is a later restructure:
  one C core (panel logic + LVGL screen) built for the ESP32 and as a
  WebAssembly simulator that replaces the HTML panel in the demo.
- **The web demo** (`tools/build_web_demo.py` → `dist/web-demo/`, for wip.computer;
  the server also serves it at `/web/`, built by `wallvol/webdemo.py`)
  runs the same pages with `wallvol/web/virtual.js` standing in for the server.
  When you change an API route or response in `server.py`, or what a page
  sends, make the same change in `virtual.js` and run `uv run tests/web_demo_test.py`
  and the flow matrix on both (`uv run tests/flows_test.py`, then with `--local`).
  The demo devices (`wallvol/drivers/sim.py` DEVICES) are listed in both.
  It's public: never give it real logins, real devices or anything private.
- **Previews for Parker:** work in progress runs on :8081 from the working
  branch's worktree, with `WALLVOL_PREVIEW="branch <name>"` (an orange bar
  on every page) and its own settings folder, so it's never mistaken for main.
  :8080 always runs main.
- Python is managed with uv: dependencies in `pyproject.toml` (Playwright is in the
  `dev` group), exact versions in `uv.lock`. Add a package with `uv add <pkg>`
  (`uv add --dev` for test tools) and commit `uv.lock`; don't use pip in `.venv`.
- **Hardware first** (Parker, 2026-10-14): the next work is the board (one knob
  changing one Sonos, and in parallel a HomePod protocol spike in C). See "Plan: hardware
  first" in docs/STATUS.md. The demo takes fixes and what the hardware work
  needs; new feature ideas go on the firmware to-do unless Parker asks for them.
- **Tests.** `uv run tests/run_all.py` runs everything (11 suites: the rules, two
  unit tests, then the web demo, the flow matrix on the web demo and on the local
  version, and the local e2e, each in Chromium and WebKit; about 15 minutes); `--quick` runs only the rules and unit tests (seconds).
  Run it before committing a change to the panel or setup pages and fix what it
  reports. When Parker reports a bug, add a test that fails without the fix.
- **The panel's rules live in `wallvol/web/panel-logic.js`** (what a turn or
  push does, which screen shows, how levels and names are shown) and their
  cases in `tests/vectors/panel_logic.json`. Change a rule there, add or update
  its case, and keep index.html only drawing. The ESP32 firmware's C port must
  pass the same cases.
- Commit after each change, with a detailed message, and add an entry to
  docs/DEVLOG.md (newest first) for anything worth knowing next session.
- docs/UX.md is the map of every control, screen state and setup step. Update it
  whenever the panel's or setup's behaviour changes.
- Protocol details and test history: docs/FINDINGS.md. Plan and progress:
  docs/PRODUCT_PLAN.md and docs/STATUS.md.
- Notes folders: private team notes, third-party datasheets, and anything
  sensitive stay out of the public repo `wip-aptik-model-01`. Everything in
  `docs/` is public.

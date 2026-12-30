# A panel that improves itself

Status: plan (Parker, 2026-10-15). Nothing here is built yet beyond what
"Today" lists.

## The idea

You ask your AI for something the panel doesn't do yet ("make Aptik work with
my Nanoleaf"). The AI writes it, it's checked and approved without anyone
waiting on a person, it ships, and your panel has it. Nothing for you to do.
Every plugin anyone makes this way is then there for everyone: a loop.

```
ask ──> AI writes the plugin ──> it proves itself ──> reviewer agent approves
 ^                                                          │
 └── everyone's panel has it <── it ships (site + update) <─┘
```

## Decided: it all runs on the panel (Parker, 2026-10-15)

- **Plugins run on the ESP32** in the panel, not on a phone, a Mac or a cloud
  core. The panel works on its own; no phone is needed day to day.
- **The phone only when something needs you**: a permission (see Kaleidoscope
  below), never as the place a plugin runs.
- **You can just ask the panel.** A microphone on the panel: walk up and say
  "change the font to Helvetica" or "make this knob work with my Nanoleaf",
  and the loop runs from your voice.

### How plugins run on the chip

Today's plugins are Python on the local server (the prototype, and the spec
for each device). The chip can't run Python, so on the panel a plugin is a
**WebAssembly module** run by a small runtime in the firmware (WAMR, which
supports the ESP32-S3):

- **Any language, written by the AI**, compiled to `.wasm` by CI. The Python
  driver stays as the reference and the test oracle.
- **Walled off.** A plugin can only call the functions the firmware gives it
  (open a socket to the hosts and ports in its manifest, read the time, report
  a level), so the manifest is enforced by the chip itself.
- **Installed over Wi-Fi without reflashing**, signed, and removable; a bad
  plugin is unloaded, not a bricked panel.
- **The same plugin interface** as `base.py` (connect, get/set level, reading),
  as host calls.
- Alternatives considered: native C per plugin (fast, but every plugin is a
  firmware rebuild and has full access), an embedded script language like
  Berry or Lua (small, but no sandboxing of network access by default).

### Voice

- **Hardware:** an I2S MEMS microphone on the board (e.g. an ICS-43434 or
  INMP441) behind a hole in the screen gang; ESP-SR for the wake word on the
  chip, so nothing is listening off the panel until it's woken.
- **After the wake word** the request goes to the AI (needs the internet),
  which answers by changing a setting, generating a plugin, or a firmware
  change (a font is a UI asset), all through the same loop and checks.
- **Who may ask:** anyone at the panel can ask for harmless settings (a font,
  a brightness). "Anyone" includes a TV or someone at a window, and the loop
  reads untrusted input (speech, vendor docs) that can carry prompt injection,
  so generating or installing a plugin, and anything that needs a permission,
  asks the owner's phone.

## Today (what the loop can stand on)

- **One plugin = one driver file.** `wallvol/drivers/<name>.py`, a small class on
  the interface in `base.py` (connect, get/set level, reading, close), plus a
  `PLUGIN` dict that says what it is. CONTRIBUTING.md is the guide an AI follows.
- **Works With lists plugins by itself.** `wallvol/plugins.py` reads every
  driver's `PLUGIN` dict without importing it; the page's Works With tab and
  the web demo's `plugins.json` are built from that. A new driver file shows up
  with no page edits.
- **Tests that run without hardware.** `tests/run_all.py`: the panel rules
  (shared cases the firmware will run too), unit tests (`test_plugins.py` fails
  a driver without a `PLUGIN` dict), and browser flows on both the web demo and
  the local server.
- **Simulated devices.** `wallvol/drivers/sim.py`: a speaker, dimmer, light,
  sauna and grill that behave like the real ones.
- **A reviewer agent.** airplay-review already reviews this repo's branches.
- **Main is PR-only**, merged by a person (Parker) today.
- **Auto Update** exists as a panel setting (simulated; the firmware's
  `esp_https_ota` from signed releases is on the firmware to-do).

## What to build, in order

1. **A plugin manifest the code can enforce.** Today's `PLUGIN` dict describes;
   it doesn't limit. Add what the plugin may touch: `network` (which protocols
   and ports, local only or which cloud host), `account` (does it take a
   login), `heats` / `locks` / `starts` (anything risky). The loader refuses a
   plugin that reaches past its manifest.
2. **A plugin test kit.** One command an AI runs on its own plugin: interface
   conformance (every method, 0-100 levels, `None` when unknown), its `PLUGIN`
   dict, a run against a simulated device of its kind, and that it never sets
   a group when asked for one speaker (CONTRIBUTING's rule). Pass/fail, with
   what to fix.
3. **Simulators per kind.** So a plugin for a device nobody here owns can still
   be exercised: a fake protocol server per kind (AirPlay-ish, HTTP JSON, MQTT,
   Matter via the bridge's test mode) that the kit points the plugin at.
4. **CI on every pull request.** GitHub Actions running `run_all.py --quick`,
   the test kit, and the browser suites. (No CI exists yet.)
5. **An automatic reviewer.** airplay-review as a GitHub check: reads the diff
   against the manifest, the rules in AGENTS.md and SECURITY.md, and the test
   kit's results. Passing makes a plugin Community; WIP's own testing makes it
   Verified.
6. **Auto-merge for plugin-only PRs.** A ruleset: a PR that only adds or changes
   files under `wallvol/drivers/` (plus their tests and docs), passes CI and has
   the reviewer's approval merges by itself. Everything else stays manual.
7. **It ships.** On merge: build the plugin to `.wasm`, sign it, rebuild the web
   demo (Works With updates); panels install it over Wi-Fi (after the owner's
   yes, below). Firmware changes (a new font) ship as a signed OTA update.
7a. **The plugin runtime on the chip.** WAMR in the firmware, the host calls
   that match `base.py`, manifest enforcement, install / remove over Wi-Fi.
7b. **Voice.** The microphone on the board, ESP-SR wake word, and the request
   path to the AI.
8. **The three paths in the product.** Verified / Community / Yours on the
   panel and in Kaleidoscope: signature check and a "which path" badge, the
   plain-words disclosure from each manifest before install, per-plugin
   choices for what asks each time, turn off / roll back, Factory reset to
   Verified (see "Three paths, and your choice").
9. **The ask, in the product.** In Kaleidoscope (and the page): "Add a device
   Aptik doesn't know" starts the loop with your AI, shows progress, and ends
   in the app's approve screen.

## Three paths, and your choice (Parker, 2026-10-15)

Not locked down like an iPhone. The panel never stops you from running what
you want; it tells you, plainly, what you're choosing.

1. **Verified.** Firmware and plugins WIP has tested and signed. The default.
   The panel checks the signature and says so ("Verified by WIP").
2. **Community.** Plugins other people (and their AIs) made that passed the
   automatic loop (the test kit, the sandbox, the reviewer agent) but that WIP
   hasn't validated. Labelled as such.
3. **Yours.** Anything you build or add yourself, firmware included. It runs.
   It's on you, not on WIP.

Stepping off Verified shows, once and in plain words, what could happen, for
example: "This plugin isn't checked by WIP. It can use your Wi-Fi to reach
192.0.2.40 on port 16021. If it misbehaves, the light might not respond or
might turn on or off on its own. You can remove it any time; Factory reset
goes back to Verified." Then it's your call. The panel always shows which path
it's on, and a reset always brings back Verified firmware.

What still holds on every path (these inform, they don't lock):

- **The sandbox.** A plugin only gets what its manifest declares, so the
  warning you read is what it can actually do.
- **Plain disclosure.** Each plugin's manifest is shown before it's installed:
  what it reaches, whether it takes a login, whether it controls something
  that heats, locks or spends.
- **Your phone for what matters to you.** Kaleidoscope (the iOS app; Lēsa is
  the consent layer, Face ID the signature) is where you choose a path,
  approve installs, see every plugin on your panels, and turn any off or roll
  it back. You decide which actions ask you each time (starting the sauna,
  unlocking).
- **Signed and reversible.** Verified releases are signed; any plugin can be
  removed; Factory reset returns to Verified.
- **No secrets in plugins.** Logins are typed in setup and stored by the
  panel, never in plugin code or the repo. When a plugin's device needs a
  token, the firmware holds it and either makes the call itself or lends it
  only to the plugin whose manifest declares it, usable only toward that
  manifest's hosts.
- **The manifest names devices the way the network does.** By mDNS name (or
  resolved once at setup), not a raw IP (which DHCP changes) or a free
  hostname (which invites DNS rebinding).
- **A plugin can't starve the panel.** CPU and memory limits (WAMR's metering
  or a watchdog), so the knob always answers.
- **An update can't widen its manifest** without asking again.
- **Heater safety lives in the firmware**, not in plugins: maximum
  temperature, auto-off, a grill never started.

This is the same shape as an agent platform (OpenClaw-style: agents that build
and run tools), with Kaleidoscope as the place you see and decide.

## Open questions

- **Firmware that isn't Verified** ("Yours"): owner-enrolled signing keys
  (Secure Boot V2 holds three key digests), or wipe the keys and rejoin with a
  fresh identity labelled "Yours". A recovery image user firmware can't
  overwrite either way. See SECURITY.md.

- **Decided:** plugins run on the chip (above). Still open: how much memory a
  plugin gets, and whether HomePod (pyatv's protocol, heavy crypto) can be a
  plugin or stays in the firmware itself.
- **Which AI answers the panel**, and where (it needs the internet for writing
  plugins; a wake word and simple commands could stay on the chip).
- **Whose repo?** Plugins in this repo, or third-party repos listed in a
  registry file that Works With reads.
- **Who may trigger the loop?** Anyone with an Aptik, or makers first.
- **Cost and abuse.** Every request is AI time and CI time; rate limits and
  de-duplication ("someone already made Nanoleaf").

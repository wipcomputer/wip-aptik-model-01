# Status

Last updated 2026-10-15. HANDOFF.md is the planning doc as exported;
PRODUCT_PLAN.md started as one and is kept current. This file tracks what has
actually been done.

## Product

A Decora wall control for the whole house: 1 to 3 knobs plus one screen and an
ESP32-S3 (2-, 3- or 4-gang plates), no hub. Each knob controls its own device
(a speaker, Master Volume, a Matter plug or dimmer, a HUUM sauna, a Traeger
grill), and the screen follows the knob being touched. Panels in a home share
one device list and stay in sync. The earlier touch-LED-bar idea is superseded.

## Phase 1: Mac proof (mostly done)

- [x] Sonos Play:5: volume read/set via SoCo while AirPlaying. Confirmed by ear and on the iPhone.
- [x] HomePod, password off: read/set via pyatv. Confirmed by ear.
- [x] HomePod, password on: works with a one-time pairing, a forced MRP
      tunnel and a Digest login. Confirmed by ear. See [FINDINGS.md](FINDINGS.md).
- [x] Home app "Allow Speaker & TV Access" must be "Anyone on the Same Network".
      "Only People Sharing This Home" is not yet tested.
- [x] Group test: three speakers AirPlaying, one HomePod halved (18.5 to 9.3, password on);
      the other two did not move on the iPhone's AirPlay sliders. Confirmed by ear and on the iPhone.
- [ ] Latency per step not recorded.
- [ ] Pairing persistence across a HomePod restart not tested.
- [ ] `spike/knob.py` keyboard "virtual knob" not written.
- [x] Syng Cell pair: volume set through a HomePod group leader
      (music started by Siri on the HomePod). Both Cells moved, others didn't. Confirmed by ear.
      Doesn't work when the iPhone leads the group.
- [x] Syng direct control, any sender: JSON-RPC `source_set_volume` over wss:8765 on the
      primary Cell, no auth. Found via the Syng Space app's own log (Mac App Store build).
      Confirmed by ear with the iPhone AirPlaying to the Cells only.
- [ ] Syng: read the current volume (needed for the panel's display).
- [x] Syng identification: `_syng._tcp` mDNS with homeID/roomID/role.

## Deviations from the plan

- Syng no longer needs the HomePod route: it has its own local control.
- Other non-Syng, non-Sonos AirPlay speakers can only be controlled through a
  HomePod group leader (music started on the HomePod).

- Plain `atvremote set_volume` does not work on a password-protected HomePod.
  `spike/homepod_pair.py` and `spike/homepod_volume.py` implement the working path.
- pyatv can report a successful volume change that never reached the speaker
  (RAOP answers from local state). Always confirm by ear.

## Web prototype (done)

`./run.sh` starts a local server with the drivers (`wallvol/drivers/`: Sonos,
HomePod, Syng, Matter, HUUM, Traeger, simulated devices) and a browser panel
drawn from the Aptik Model 1 mockups. It changes the real devices. Interaction,
decided 2026-10-13: push the knob or touch the screen to wake it; double-push
the knob or tap the mute circle to mute; triple-push for the MENU (Devices,
Settings); hold the knob ~6 s to lock (on a sauna, holding starts or stops it).
The full map is [UX.md](UX.md). The browser panel is the behaviour spec for
the firmware.

- [x] Out-of-box setup simulated: factory reset → setup code → phone flow (Wi-Fi sim,
      live speaker scan, name and location, real HomePod pairing) → panel live. ESP32-style chip
      log narrates each step. Installable as the `wallvol` command (pyproject.toml).
- [x] One panel controls many devices: triple-push the knob for the MENU → Devices
      (switch, or + Add device). Devices sync across all panels in the home; each
      knob keeps its own active device. AirPlay password asked once per home.
- [x] Master Volume (in Devices with 2+ speakers): all speakers together, balance kept.
- [x] MENU and Settings: Brightness, Dim Brightness (asleep at 30 % by default),
      Temperature °F / °C, Name (typed on the iPhone), Auto Update, Lock panel.
      1 click picks, 2 go back, 3 go to the top MENU; lists end with ‹ Back / Exit.
- [x] Sauna start / stop by long press (timer ring or knob), session countdown ring.
- [x] Up to 3 knobs + one screen (2/3/4-gang plates); each knob its own device; screen follows the focused knob.
- [x] Device kinds: level (%), temperature (°F or °C target), switch (on/off). Demo devices (virtual HomePods, Syng, Sonos, sauna, grill, light, dimmer) start unplugged locally and plugged in on the web demo; plugged in, the scan finds them like real ones (same list in both).
- [~] Real driver: Matter plugs/dimmers (e.g. Tapo P400M 2-outlet plug and P430M dimmer). Bridge + driver + setup step built; awaiting a pairing code to test.
- [x] Real driver: HUUM sauna. Tested against a real HUUM sauna (heating, 90 °C target = 194 °F, NOW 192 °F), renamed "Backyard Sauna" on the panel, with the session ring and time left from its startDate / endDate. Start / stop and target changes from the panel tested on a real sauna; a target change first reset the session timer, fixed by sending the running session's startDate / endDate (to confirm in the HUUM app).
- [ ] HUUM sauna name and sauna list: the API we use (api.huum.eu/action/home/status) has no name and only one sauna; 16 guessed paths (saunas, info, user, profile, v1/v2...) all 404. The new HUUM app shows names and "Add sauna" (Sauna ID + code), so it uses an undocumented API. Next step: capture the app's traffic (e.g. Proxyman on the iPhone) to find it. Until then the name is typed in setup ("e.g. Backyard Sauna") or in Settings → Name, "+ Add sauna" is commented out, and the README asks for help from anyone with two saunas.
- [~] Real driver: Traeger grill. Built (Cognito sign-in, MQTT status, set temperature only while cooking, never start/stop); awaiting a live grill test.
- [x] Web demo for wip.computer (2026-10-14): the same pages as static files, with
      `wallvol/web/virtual.js` standing in for the server (`tools/build_web_demo.py`,
      `tests/web_demo_test.py`). Demo devices only, all plugged in at first; no server, no
      real devices, no logins asked; a Run at home tab with the download steps and a
      prompt for your coding agent.
- [x] One server, two pages (2026-10-14): /local is the real thing (/ goes there), /web/ the
      web demo (built on the fly by `wallvol/webdemo.py`; never gets the API token; its own
      browser storage).
- [x] Landing-page design (2026-10-14): wip.computer's header ("Open source on GitHub"), type,
      white page and footer; hero "Aptik, Model 1" with "Local Demo" / "The missing control
      knob.", the buttons under it, then the copy (Make it yours) left-aligned in one 680px
      column; the QR hint above the panel fades up once "Make it yours" passes under the header.
- [x] Aptik naming (2026-10-14): "Aptik, Model 1" on the page, setup opening straight on
      Step 1 of 3 (Wi-Fi) on the phone (no intro screen, 2026-10-15), "Aptik Model 1" in the chip log; a panel is named by its Panel Name in
      setup or Settings → Names (or a double-click on its pill), else "Wall Panel N"; Reset {panel} forgets it.
- [x] Where and what (2026-10-15): the screen's top line is the device's location (DEN), the
      second its model (HOMEPOD MINI, from the network for a real HomePod). The phone's Names
      (setup and Settings → Names): Panel Name, Location Name, Device Name; saved in place.
- [x] Several panels you can see (2026-10-14): pills under the panel (double-click to rename,
      + Add panel, − Remove {name}); the other panels peek out behind the plate, click to
      switch (a quick dim and the screws turning 15°).
- [x] Tabs (2026-10-16): row 1 under the hero's copy: Virtual Aptik (the panel itself,
      opens on every load), Virtual Devices, Real-time Log (three knob cards, greyed when the panel lacks
      that knob; Tap iPhone while locked; the chip log; Factory reset virtual Aptik), Build of Materials.
      Row 2 below: Works With (a card per plugin, from its PLUGIN dict), UI/UX Considerations
      ("We have opinions"), Run at home (web only). The intro (CTAs and copy) goes away once
      a device is set up, back after a factory reset. No Settings tab. Knobs: + / − on the last knob's
      insert corner (2026-10-15). Size (− / +, Actual size…, Reset)
      sits behind a small tape measure on the panel's left (2026-10-15).
- [x] Setup screen (2026-10-14): boot (WIP logo sprite, then a fade), "Hello." / "Scan with
      iPhone" in 26 languages, a real QR drawn as light dots, dims after 10 s (knob or
      touch wakes it).
- [x] Brightness / Dim Brightness: tap or slide the bar, push or tap to save. Moving the
      pointer onto the screen wakes it, like a touch.
- [ ] Put the web demo on wip.computer: pick its URL, rsync `dist/web-demo/` to the site's
      static lane.
- [ ] Try setup from a real iPhone with `--lan`, and check the iPhone Camera reads the light-on-dark setup code.
- [ ] Real-hardware design for panel-to-panel sync (local network peer sync, or via the iOS app).
- [ ] Remove a speaker from the home (no UI yet).
- [ ] Add an "Offline" screen state to the mockups (the prototype shows OFFLINE in red).
- [ ] Restyle the plate after the Buster + Punch brushed-steel look (on hold, Parker's call).
- [ ] Pair additional HomePods (including HomePod mini) to confirm multi-HomePod home password reuse.

## Plan: hardware first (decided 2026-10-14)

The Mac proof is done; the open risk is the device. The firmware builds but
has never run on a board (no board yet), the HomePod driver on the chip isn't
started, and every demo feature adds to the firmware to-do below. So the next
work is **one physical knob changing one speaker reliably**, and finding out
early whether the HomePod protocol fits on the chip.

**Demo: slow down.** Finish what's in flight (the web-demo branch, PR #6), then
the demo takes fixes and whatever the hardware work needs. New feature ideas go on
the firmware to-do (or "Later") unless Parker asks for them.

1. **Order the desk prototype parts** ([hardware/BUY.md](../hardware/BUY.md)):
   the Waveshare ESP32-S3-Touch-LCD-1.9 (**touch** version), 1-3 push encoders
   (Bourns PEC11R or an EC11 module), knob caps, jumpers, a USB-C data cable.
   *Done when:* the parts are on the desk.
2. **Bring up the board.** Pins from Waveshare's schematic / demo code (they're
   unverified in menuconfig), display offset, touch, encoder direction and
   detents, Wi-Fi. *Done when:* the volume screen draws and touch, turns and
   pushes show in the serial log.
3. **First real loop: one knob, one Sonos** (Play:5). Sonos is one HTTP request
   from the chip, so this tests the board, not the protocol.
   *Done when:*
   - every detent changes the speaker, confirmed by ear;
   - turn-to-change latency is measured (target: under 200 ms);
   - 100 fast turns: no missed or doubled steps;
   - it recovers on its own from a Wi-Fi drop and a speaker restart, and runs
     24 h without a reboot.
4. **HomePod spike, in parallel with 1-3.** The protocol is the real unknown:
   SRP-3072 pair-setup with the AirPlay password, Ed25519 / X25519
   pair-verify, ChaCha20-Poly1305, Digest on the tunnel's RTSP SETUP, then the
   MRP volume message (see [FINDINGS.md](FINDINGS.md) → HomePod, password on).
   - Write it in C against the real HomePod from the Mac first (same crypto
     libraries as ESP-IDF: mbedtls, libsodium; nanopb for MRP's protobuf),
     using `spike/homepod_pair.py` / `homepod_volume.py` and pyatv as the
     reference. Then move it to the board. Espressif's HomeKit SDK has SRP-6a
     code (the accessory side; we need the controller side) worth a look.
   - Careful with the real HomePod: failed pair-setups make it refuse pairing
     for longer each time. Check the C code against captured exchanges and
     pyatv's own test vectors first; confirm before each attempt on a real speaker,
     and never retry in a loop.
   - SRP-3072 may take seconds on the chip. That's fine: it runs once, at
     pairing.
   - *Done when:* the board sets a password-protected HomePod's volume,
     confirmed by ear, and the pairing survives a reboot of the panel and of
     the HomePod.
   - *Decision point* if it doesn't come together in a fixed time box (about
     two weeks of work): a Linux-class module as the panel's brain (see the
     risks in PRODUCT_PLAN.md), HomePod through a hub, or ship Sonos / Syng
     first and add HomePod later.
5. **Then** the C core + WebAssembly simulator restructure, and port the
   firmware to-do list in one go.

Cheap side runs that need no hardware, when ready: Matter pairing
(Tapo P400M / P430M), the Traeger account, phase 1 leftovers (latency on the
Mac for a baseline, pairing after a HomePod restart).

## Plan: a panel that improves itself (2026-10-15)

You ask your AI for a device Aptik doesn't support; it writes the plugin, the
plugin proves itself against simulators and a test kit, a reviewer agent
approves, it ships, and the owner allows it in the Kaleidoscope iOS app. The
plan, what exists, what to build in order, guardrails and open questions:
docs/SELF_IMPROVING.md. Decided (Parker): plugins run on the panel's ESP32 (as
WebAssembly, in a runtime in the firmware), the phone only for permissions, and
a microphone on the panel so you can ask by voice. Three paths, not locked down:
Verified (WIP-signed), Community (passed the automatic checks), Yours (on you),
with plain words about what could happen when you step off Verified.

## Plan: secure links between devices (2026-10-15)

Panel ↔ panel sync has no real protocol yet; phone ↔ panel is plain HTTP on
`--lan`; secrets are plain files. Plan: a key pair per panel kept on the chip,
a home group with certificates issued from the phone, mutually authenticated
encrypted sessions (TLS 1.3 / Noise, or Matter's own), signed sync, encrypted
storage. Table of every link: SECURITY.md.

## Plan: set up on the table (2026-10-15)

A bench rack like a Eurorack case: one power brick, a low-voltage bus, slots
for several panels, so you set them all up at the kitchen table before they go
in the wall. hardware/BENCH.md.

## To do: turn into PRDs and feature specs (Parker, 2026-10-17)

Everything Parker has asked for and parked, in one list. Each becomes a PRD or a
feature spec once his Mac is set up for it; details are in the plan sections below.

**The Build of Materials and the 3D builder**
- [ ] Options per part: the parts list and the 3D builder pick a route per slot (e.g. the
      brain: DevKitC-1 route or Adafruit Qualia route), and everything it needs follows.
- [ ] Suppliers per part, with prices and links; packages ("everything from DigiKey",
      "the made parts from SendCutSend"), changing one part without the rest.
- [ ] Totals per supplier and for the whole build, as you choose.
- [ ] Several BOMs: save and compare configurations.
- [ ] "Tested": mark configurations that were built and tested together; the rest
      "untested". Every version gets its own build test.
- [ ] The 3D model and viewer follow the chosen configuration.
- [ ] One catalog file (parts, options, suppliers, dated prices) that the BOM tab, the
      viewer, PARTS.md and BUY.md are made from.
- [ ] Suppliers and makers add their own parts (a board, a CNC-milled face in another
      metal...): with the 3D file, the maker's drawing, fit dimensions, pinout, what it
      replaces, price and link; it must pass the clash check; "untested" until built.
      A parts guide next to CONTRIBUTING.md.
- [ ] The Build of Materials heading: "To print, mill or cut"? (asked; no answer yet)

**Parts to settle**
- [ ] The 44-pin ESP32-S3 screw-terminal expansion board: buy one, measure its holes and
      outline, update the model; check what its flat ribbon connector is wired for.
- [ ] The Adafruit Qualia ESP32-S3 option: check the Newhaven's 40-pin pinout against
      Qualia's RGB-666 connector, its 6-pin touch breakout, and Adafruit's published
      drawings; then decide on it.
- [ ] Pins: a three-knob panel is short on the DevKitC-1 (about 37 needed): an I/O
      expander, or the Qualia. A pin table to check before wiring.
- [ ] SendCutSend: confirm M2.5 is on their tap list (else heat-set inserts, as modeled).
- [ ] The cover: test touch through 2 mm smoked acrylic against 2 mm glass, bonded.
- [ ] The knurled thumb screw (McMaster 93585A190) Parker liked: as plate screws, the
      knob's look, or both? (asked)
- [ ] Tap with NFC: a dynamic tag (ST25DV, the ESP32 writes the link) with its antenna
      in a strip at the top of the screen, behind the cover; "Tap with NFC is coming".

**Security (airplay-review's full pass on PR #7, 2026-10-18; next PR, in this order)**
- [x] The server enforces the lock: a locked panel refuses every state-changing route but
      unlock (volume, a sauna start, a new passcode, reset and delete all get through today).
- [x] Clickjacking: Content-Security-Policy frame-ancestors 'self' and X-Frame-Options
      SAMEORIGIN on every response (including /hardware and /web), with a test.
- [x] Firmware: never log the HUUM password (its own credentials field), gate the unlock
      key's log behind a dev setting, and verify TLS (embed Syng's CA; drop the global flags).
      Done, not yet built; Syng needs `main/drivers/syng-ca.pem` (we don't have it yet).
- [x] config.tmp is gitignored, and private files are created 0600 (not chmodded after).
- [ ] --lan is plain http: refuse cloud logins and the AirPlay password over it until there's
      TLS; document the rest in SECURITY.md. Documented, and the server warns at start;
      refusing logins waits on Parker (it would stop phone setup of a password HomePod).
- [x] The public export (release script) must leave out
      private notes folders as well as ai/. Merged 2026-10-18 (that repo's PR #425, 1fa894b): it exports only
      main as committed (matching origin/main), never private notes folders, and refuses otherwise.
      Pull the toolbox's main before the next export.
- [ ] Low, one batch: ask before reusing the saved AirPlay password on a new HomePod; the
      Matter bridge's fixed port and secret; Keychain AfterFirstUnlockThisDeviceOnly (iOS app). Never publish the private
      repo's history (it holds retired Matter keys). Done 2026-10-18: a growing, persisted code
      lockout; persisted unlock nonces; no token in a loopback QR; byte-compare the token; the
      account email not logged; 192.0.2.x in examples; three.js and qrcode.js vendored;
      Traeger's cool down no longer counts as cooking.

**Outside the home (Parker, 2026-10-18)**
- [ ] Local by default, and remote only one way: install Kaleidoscope, and Lēsa links your
      home to Work In Progress with your passkey. No other remote path (no port forwarding,
      no third-party tunnels); without Kaleidoscope it stays local. Then the web version
      shows your real devices and you set them up "as if local": the web demo becomes
      your real home. This is how people come to install LDM OS / Kaleidoscope on their Mac
      (the always-on core: iPhone, your Mac or WIP Cloud). Open: setup only, or control
      from anywhere too; end-to-end encryption between your browser and your home (WIP
      relays only what it can't read); per-device grants by Lēsa, revocable.
      Design draft: docs/REMOTE.md (builds on the Codex Remote Control relay and passkey
      sign-in; adds a pinned home key, the home checking the passkey itself, per-device
      grants, Face ID per heater action).
- [ ] Passkeys, the opinion behind it (Parker, 2026-10-18): Tailscale and tmux are incredible
      but not consumer products; strong passwords (13+ characters, uncrackable) are OK; the
      future is no passwords, all passkeys: on your phone, saved by Apple, because Apple
      (a trillion-dollar company whose business is this) has the best security and the best
      record for privacy, and will do the work. So WIP builds a whole infrastructure on top
      of passkeys with Apple, for storing passkeys and passwords, though Apple hasn't laid
      out this path itself. Needs: passkey recovery. Proposed opinions line: "Tailscale and
      tmux are incredible, but they're not consumer products. A strong password is fine.
      But the future has no passwords: passkeys, on your iPhone, kept by Apple. Apple has
      the best record for security and privacy, and they do that work, so we build on top
      of it. Outside your home, Aptik works one way: Kaleidoscope and Lēsa link it to Work
      In Progress with your passkey."
- [x] The opinions lines (on the page, 2026-10-18; Parker: "put that in the opinions page"): "Aptik works only on your
      home network, on purpose. To use it outside your home, install Kaleidoscope: Lēsa
      links your home with your Work In Progress passkey. That's the only way in. Without
      it, everything stays local."

**Devices to add**
- [ ] Air conditioners, starting with Mitsubishi Electric mini-splits (Parker: "we have to
      solve this too!", after a post about their remote). The dial: set temperature, one
      click on / off, the room's temperature on screen; modes stay on the phone. Look at
      Kumo Cloud / MELCloud, and the indoor unit's local CN105 port.

**The panel and the demo**
- [ ] A newly installed device shows on the screen right away without becoming the
      default (until the screen sleeps?) (asked)
- [ ] The grill: the opinions say "temperature and off", but the Traeger plugin never
      starts or stops a grill (safety). Which is right?
- [ ] The tagline's typing rotation (built, switched off: TAGLINE_TYPES).
- [ ] The plugin guide makes a plugin that's ready to PR (local demo, firmware, demo
      stand-in, tests, security, checklist).
- [ ] From airplay-review: one render step instead of redraws racing taps; a shared API
      contract test for server.py and virtual.js; index.html split into files by area;
      four small comment nits.
- [ ] The firmware to-do (below) for everything the demo does that the chip doesn't yet.

## Plan: a Build of Materials you configure (captured, not built; Parker 2026-10-17)

Parker: the parts list and the 3D builder should work together, with a selector for
every part: "you select what you want and it auto updates". Not now (it's feature
creep before the first build), but it's what he'll want when he starts building.

- **Options per part, not one fixed list.** Each slot has its choices, e.g. the brain:
  the DevKitC-1 route (DevKitC-1 + screw-terminal expansion board + FPC adapter +
  backlight driver) or the Adafruit Qualia ESP32-S3 route (Qualia + a 6-pin touch
  breakout). Picking one changes every part it needs, the 3D model, and the cost.
- **Where to buy each part, and what it costs.** Every part lists its suppliers
  (DigiKey, Adafruit, Home Depot, SendCutSend, Slant 3D, print it yourself...), with a
  price and a link. Pick a supplier per part, or a package: "everything from DigiKey",
  "all the made parts from SendCutSend", then change one part (the Qualia from
  Adafruit) and only that line moves. Totals per supplier and for the whole build.
- **Several BOMs.** A configuration (the choices plus suppliers) is a BOM of its own;
  save and compare them.
- **Tested.** The selector marks what's been built and tested: a "Tested" configuration
  is the one we stand behind, every part in it tried together. Others are "untested"
  until someone builds one. Each version needs its own build test.
- **The model follows.** model.py builds every option's parts, tagged by option; the
  viewer and the BOM tab show the selected configuration only.
- Data: one catalog file (parts, options, suppliers, prices with the date they were
  checked) that the BOM tab, the viewer and PARTS.md / BUY.md are generated from.
- **Suppliers add their own parts** (Parker: "oh, I have this board, you can have it",
  "I can CNC mill just the front in really cool metals"). Like a plugin adds a device,
  a supplier or maker adds a part: to a slot it fits (a brain, a face, a knob, the cover),
  with everything the model needs: its 3D file (STEP), the maker's drawing or datasheet
  (saved in hardware/datasheets), the dimensions that matter for fit, its pinout if it's
  electronic, what it replaces or needs alongside it, a price and where to buy it. The
  build checks it fits (the clash check against every other part) before the PR; it
  shows as "untested" until someone builds one. A parts guide, next to CONTRIBUTING.md
  for plugins.

## Plan: the plugin guide makes a plugin that's ready to PR (to do, Parker 2026-10-16)

Parker tried the Works With prompt ("Read CONTRIBUTING.md ... write an Aptik plugin
for my [device name]"); the agent found that CONTRIBUTING.md covers Python drivers
for the prototype only, not plugins or the chip. CONTRIBUTING.md should take a
contributor (or their AI) all the way to a plugin that works in the local demo and
in the firmware, with everything needed before the PR: the driver and its PLUGIN
dict (official / api), a demo stand-in (sim.py and virtual.js) so the web demo and
the flow matrix can exercise it, tests (test_plugins plus the driver's own unit
test), the firmware side (today a C driver; later the on-chip WebAssembly plugin,
see "a panel that improves itself"), security notes (local only, no secrets in the
repo), and a pre-PR checklist (run_all.py green, docs, DEVLOG). Covered later.

## Phase 2: firmware (started 2026-10-13)

- [x] ESP-IDF project builds for ESP32-S3 (Waveshare ESP32-S3-Touch-LCD-1.9). See firmware/README.md.
- [x] Screen (LVGL), touch, encoders, Wi-Fi, panel behaviour, Sonos and Syng drivers written.
- [ ] Order the desk prototype parts (hardware/BUY.md). Step 1 of the plan above.
- [ ] Bring-up on the board: verify pins, display offset, touch, encoder direction.
- [ ] First "turn the knob, the speaker changes" on real hardware (Sonos first).
- [ ] MENU / Devices / Settings, setup screen, BLE provisioning, OTA updater (see the firmware to-do below).
- [ ] HomePod driver on the chip: the spike in step 4 of the plan above.

## Apps and extras

- [x] Apple Watch sauna app stub (apps/watch-sauna): builds and runs in the simulator with the demo sauna.
- [ ] Try the watch app with the real HUUM account and on a real watch.
- [x] NFC unlock in the demo: per-panel key handed to the iPhone at setup, lock held by the panel, HMAC-SHA256 signed unlock with timestamp + single-use nonce, phone unlock screen (Face ID simulated).
- [x] 4-digit unlock code (set on the panel at the first lock: SET CODE / CONFIRM CODE; salted hash; knob or touch keypad; 5 tries then 30 s) in the demo.
- [ ] Unlock code on the ESP32 screen.
- [x] Apple: Developer Program and the wip.computer domain already in place (docs/APPLE.md).
- [ ] NFC unlock on the ESP32 (lock in NVS, verify the HMAC) and in the real iOS app (Keychain, Core NFC tag URL, Face ID).

## Testing

- [x] tests/e2e_test.py: the local demo in Chromium and WebKit: page and /web/ beside /local, security, setup, sign-ins, Matter, demo devices (plug in, OFFLINE), tabs, per-knob status, panel rename, knob, codes, NFC unlock, Master Volume, sauna start / stop and timer, °F / °C, menus and Settings, rename, dimming, reset.
- [x] tests/web_demo_test.py: the web demo built as static files: hello and boot, setup with the 8 demo devices, unplug / OFFLINE, storage across a reload, peeking panels, Factory reset, the hero copy and QR hint, no /api request leaving the page.
- [x] tests/flows_test.py: the flow matrix (knob counts, empty knobs, the phone left open, panels, the menu path, demo devices, Master Volume, Factory reset), 34 checks, on the web demo and with `--local` on server.py, so the two servers can't drift apart.
- [x] tests/panel_logic_test.mjs: the panel's rules against tests/vectors/panel_logic.json (91 cases), shared with the future firmware port.
- [x] tests/run_all.py: all 11 suites, in Chromium and WebKit (`--quick`: rules and unit tests only).
- [x] tests/test_huum.py: the HUUM driver against a captured real reply.
- [x] Real-account run: HUUM sign-in and live status.
- [ ] Real-account runs: Traeger, Matter pairing; HUUM target change / stop.

## Firmware parity with the demo (deferred while features are moving fast)

Decision (Parker, 2026-10-13): keep the HTML demo as the place to try
features for now. Later, restructure into one C core (panel logic + LVGL
screen) with an ESP32 build and a WebAssembly simulator build that becomes
the demo (the industry-standard "simulator from the same code" setup), and
port everything below in one go. Emscripten is installed for that.

### Security

- [x] Demo server API locked down (Host allowlist, JSON + Origin, per-launch
      token incl. the QR link for the phone, Matter bridge secret, device error
      text as text). See SECURITY.md. Firmware to-do: the panel's own local API
      needs the same (and pairing-based auth for the iPhone app).

### Firmware to-do (demo features not on the chip yet)

Porting is deferred (Parker, 2026-10-13); this is everything panel-side the chip
needs, once each. [brackets] = a rule in `wallvol/web/panel-logic.js` with cases
in `tests/vectors/panel_logic.json`, which the C port must pass.

**The 2.9" display** (the wall mockup and product, Parker 2026-10-15; the desk
prototype stays on the Waveshare 1.9" board for now)
- Driver for the Newhaven NHD-2.9-376960AF-ASXP-CTP: ST7701S set up over SPI, then
  the S3's RGB LCD peripheral (esp_lcd_panel_rgb) with a PSRAM frame buffer;
  FT5426 touch over I2C; 6 V backlight via a boost and PWM.
- Layout for 376×960: what shows through the opening is the picture's full width and
  66.2 of its 68.68 mm height, so the plate hides about 1.2 mm (17 px) at each end; draw inside that.
- A new pin map (RGB takes about 20 GPIOs) alongside 1-3 encoders.
- Touch through the 2 mm acrylic cover: raise the FT5426's sensitivity (its threshold
  registers) and check taps and slides at the edges of the window.

**Knob and screen**
- Turn: 2 % a detent, an unknown level starts at 20; on a sauna the knob sets the
  target, live only while it's on [turn].
- Clicks (350 ms gap): 1 = wake or dim, 2 = mute (on / off for a switch), 3 = the
  MENU from any screen, setup and Add Device codes included; a locked panel sends
  every push to its code [push]. (The chip today: 1 = wake, 2 = mute, 3 = a log line.)
- One tap on the main screen (a push, or the glass away from its controls): asleep, it
  wakes; awake 800 ms or more, it dims; just woken, it stays awake [tap].
- Idle after 6 s to Dim Brightness (30 % by default, not dark), but never while the phone
  (setup, names) is open. Boot (the logo) only for a panel that isn't set up, and after a
  factory reset; a set-up panel starts lit. Every list ends with ‹ Back (the code pad too). Settings bars: turn
  = 5 %, tap or slide to set; Brightness 10-100, Dim 0-100 [adjustTurn, adjustAt].
- Which screen shows: an open menu, then a Settings bar, then a setup code (new panel,
  adding, or a knob with no device), then the device [screen, emptyKnob].
- Title: the device's location over its model (DEN / HOMEPOD MINI), KNOB n with 2+
  knobs; level, temperature (°F / °C for the home) or ON / OFF [shown, temp].
- A knob with no device: "Add Device" and its own code (not "NO DEVICE"); a push never
  picks a device for it [emptyKnob, push].
- Mute: double push or the circle; the level is remembered [mute]. No lines on the
  screen: a highlight is bright text on a 5 % white rectangle.
- Lock: hold ~3 s, then a 3 s ring; first lock sets a 4-digit code (SET / CONFIRM
  CODE); unlock with the keypad (turn and push, or tap) or a signed iPhone tap.
- Sauna: hold the timer ring or the knob (nothing for 1 s, then a 1.5 s white ring) to
  start / stop; the ring empties over
  the session with the time left; a target change keeps the session (HUUM startDate /
  endDate). A grill is never started or stopped.
- Live readings under the level (NOW, PROBE, DOOR OPEN).

**Menus**
- MENU: Devices (this knob's device, Master Volume with 2+ speakers, + Add device) and
  Settings (Brightness, Dim Brightness, Temperature, Names, Auto Update, Lock panel;
  Lock is hidden until the panel is set up). 1 click picks, 2 go back, 3 go to the top;
  lists end with ‹ Back or Exit and scroll [push].
- Device lists show the location over the device's name, like the screen.
- Tap the name: KNOB TARGET, every device of that kind, then Change names in its own
  section (+ Add sauna is off). Double-tap a temperature: °F / °C.
- Change names (and Settings → Name) shows a code for the iPhone, like setup's, with the
  names page's link [screen: handoff; push: handoff-cancel]; a turn or a minute puts it
  away. Later: the same handoff by NFC tap (ST25DV, the ESP32 writes the link).
- Add Device on a knob that has a device: the code goes away once a phone opens it or a
  new device is installed; the knob keeps its default.
- Names, typed on the iPhone: Panel Name, Location Name, Device Name. Defaults come from
  the device (the name it announces on the network = location, its model = device name),
  never from the panel's name.

**Setup screen**
- Boot animation (the WIP logo sprite, then a fade). "Hello." / "Scan with iPhone" in 26
  languages, ~7 s each, every third English, a pulse on arrival [helloIndex].
- The code as light round dots with rounded corner markers; it dims after 10 s untouched,
  a knob or a touch wakes it. Each knob has its own code [setupQuery].

**The panel**
- 1-3 knobs (the hardware's gang count). Its name, else "Wall Panel N" [panelLabel];
  "N Knob(s)" [knobsLabel]. Reset {panel} forgets its settings and its name.
- Several devices per knob; panel sync (a device set up on one panel is on all); BLE
  setup from the iPhone; Auto Update (OTA from signed GitHub releases, nightly, with a
  rollback partition; per panel); the local API's token and pairing-based auth.

**Drivers:** HomePod (pairing, encryption, MRP, Digest), Matter, Traeger, Master
Volume, HUUM start / stop and session timer. Report a device's model from discovery
when the network gives one (as discover.py does for HomePod and Sonos).

**Not firmware** (the web page around the panel only): theater mode and the phone's
slide-in, the tape measure (Size), the panel pills and peeks, the knob + / − on the
plate (on real hardware the plate decides), the tabs (Virtual Aptik, Virtual Devices,
Real-time Log, Build of Materials; Works With, UI/UX Considerations, Run at home), the hero and its copy
(hidden once a device is set up), the QR hint,
and waking the screen when the cursor moves over it.

**The rules come with tests.** `wallvol/web/panel-logic.js` holds the panel's
decision rules (turn, push, mute, which screen shows, level display, Settings
bars, names, the greeting order) and `tests/vectors/panel_logic.json` their
cases (105 today). The firmware to-do here: port those rules to one C file in
`firmware/main/` and add a host test (built and run on the Mac, no board
needed) that runs every case in the JSON file, so the chip and the demo can't
drift apart.

# Dev log

The running story of the project, newest first: what was done, decided,
tested, and left open, so anyone (or any AI) can pick up where the last
session stopped. Commit messages carry the full detail of each change; this
log ties them together, including the dead ends and the reasons behind
decisions. Times are local (Pacific).

---

## 2026-12-30

**Rename public repo and sanitize public docs.**
- Updated public repo references from `wipcomputer/airplay-manual-vol` to
  `wipcomputer/wip-aptik-model-01`.
- Replaced personal sauna and HUUM account references in public docs with a
  fictional `"Backyard Sauna"` example and removed internal storage paths from
  `docs/`.

**Move manufacturer datasheets into private storage.**
- Moved the 12 third-party manufacturer PDFs, PNGs, and DXF out of `hardware/datasheets/` into
  private internal storage so they are never redistributed in the public repo.
- Updated `hardware/datasheets/README.md` (source links only), `hardware/PARTS.md` (direct maker
  URLs for Bourns and Kilo), and `hardware/cad/model.py` comments.

**3D viewer fix: avoid canceled STL requests in Chromium over HTTPS.**
- `hardware/viewer.html` previously used Three.js `FileLoader` (`loader.loadAsync`), whose
  `ReadableStream` progress wrapper triggered Chromium `net::ERR_ABORTED` `requestfailed` events on
  STL loads over HTTPS even while rendering all 26 parts.
- Switched to `fetch()` + `loader.parse(await res.arrayBuffer())` without modifying vendored
  Three.js files (preserving all SRI hashes).
- Expanded the `viewer()` check in `tests/web_demo_test.py` to open `hardware/viewer.html?knobs=1`,
  wait for all 26 parts with `#err` hidden, and assert zero `requestfailed` events.

**Web demo build fix: preserve `/unlock-code` API route.**
- `wallvol/webdemo.py` previously replaced every `'/unlock` substring with `'unlock.html`, which
  rewrote `api('/unlock-code')` in the built `index.html` to `api('unlock.html-code')` and caused
  PIN unlock in the static web demo to hit 404.
- Narrowed `LINKS` and `LEFTOVER` so only navigation links (`/setup` and `/unlock` followed by
  `$`, `?`, or closing quote/backtick) are rewritten to `setup.html` / `unlock.html`.
- Added a lock-and-unlock PIN regression test in `tests/web_demo_test.py` (plus a static build
  check confirming `api('/unlock-code')` is preserved).

---

## 2026-10-18

**Security pass (airplay-review's list on PR #7), branch web-demo.**
- The server enforces the lock (`lock_middleware` in server.py, mirrored in virtual.js): a locked
  panel answers 423 to every state-changing route except unlock, unlock-code, screen, event and
  relocking. Before, only the panel's own page honoured the lock; any API caller could change the
  volume, start the sauna, set a new passcode or reset. Test: `locked_and_framed()` in test_security.py.
- Every response carries `Content-Security-Policy: frame-ancestors 'self'` and
  `X-Frame-Options: SAMEORIGIN` (`frame_guard`), errors included, so no other site can frame the
  pages and trick a click. The API token is compared as bytes with `hmac.compare_digest`.
- Private files are created 0600 (`store.write_private`: `os.open` with the mode, then `fchmod`),
  not written and chmodded after; `config.tmp` and `*.tmp` are gitignored.
- Firmware (not built here: no ESP-IDF on this Mac; check with `idf.py build` on the next build):
  - The HUUM login has its own setting (*Knob n login*) and `device_t.login`; `host` is only an
    address and is the only thing logged. Cloud drivers set `cloud_host` (HUUM: api.huum.eu).
  - A newly generated unlock key is logged only with `WVP_DEV_LOG_UNLOCK_KEY` (off by default).
  - `CONFIG_ESP_TLS_INSECURE` and `CONFIG_ESP_TLS_SKIP_SERVER_CERT_VERIFY` are gone: with them,
    any connection that forgot its CA silently skipped the check. Syng verifies against Syng's CA
    from `main/drivers/syng-ca.pem`, embedded when present (gitignored: it's Syng's); without it
    the Syng driver logs an error and refuses to connect. We don't have the CA file yet.
- `--lan` is plain HTTP (item 5): SECURITY.md says what crosses the Wi-Fi and how to use it
  safely, and `serve` prints a one-line warning with `--lan`. Refusing logins over `--lan` waits on
  Parker, since it would stop setting up a password HomePod from his phone.
- Low batch, part one: the wrong-code lockout lives in config.json (`code_lockout`: fails, until,
  strikes) and doubles with each lockout (30 s, 60 s, ... up to an hour; the right code clears it),
  so restarting the server no longer gives a guesser fresh tries. Used signed-unlock nonces live there
  too (`unlock_nonces`, pruned after 2 min), so a captured unlock can't be replayed after a restart.
  virtual.js mirrors the growing lockout. Test: `restarts_remember()` (it keeps the Matter bridge mocked
  for the server's whole life: otherwise startup waits 30 s for the bridge and the lockout expires).
- The sign-in chip line no longer names the account email. The QR link has no `&t=` when it points at
  this computer (no `--lan`): local pages get the token from the server anyway. Examples use 192.0.2.x
  (config.example.json, FINDINGS, SELF_IMPROVING) instead of addresses that look like a real home's.
- three.js 0.160.0 (the 3D viewer) and qrcode.js 1.0.0 (the setup code) are vendored in
  `wallvol/web/vendor/` (README there: versions, sources, licenses, SHA-384), served at `/vendor/` and
  `/web/vendor/` and copied into the static build. Downloaded files matched the hashes the pages already
  pinned; the pages keep checking them (`integrity`). So the panel's own pages need no internet and tell
  no CDN who's visiting. Checked in Chromium and WebKit: QRCode defined at /local and /web/, the viewer
  lists its 26 parts at /hardware/ and /web/hardware/, no requests to a CDN. Still external: the
  wip.computer sprite (assets/sprites.png) and the web fonts, which are the site's look.
- Traeger: `system_status` 8 is "cool down" (checked against the Home Assistant integration's
  const.py), and the driver counted it as cooking (range(4, 9)), so the knob could send a new
  temperature to a grill its owner had just turned off. Now only 4-7 (igniting, preheating, manual and
  custom cook) can be adjusted; cool down reads as off, with "COOLING DOWN" on the screen.
- airplay-review approved ae3d3e1..68316ef. Its notes: SECURITY.md now says the lock protects one
  panel and the token is the home's key (a token holder can add an unlocked panel and drive any device);
  firmware/README says to `idf.py fullclean` and delete an old `sdkconfig` (it keeps the insecure TLS
  flags) and that the changes aren't compiled yet. The PR body must say "firmware not compiled".
- A bad body to `/lock` (not JSON, or not an object) gave a 500, on a locked panel (in lock_middleware)
  and an unlocked one (set_lock); both now answer 400, tested. (airplay-review's note 2.)
- Full run 2026-10-18: 12 suites green on rerun. The first rerun's flow failures were a port clash
  (8298 held by another run) and, under load average 11, two WebKit timing flakes that passed alone.
- deploy-public.sh (updated separately): both copies
  (scripts/ and the tools/deploy-public CLI) export `git archive main` only after checking it equals
  origin/main, drop private notes folders and dev artifacts at any depth, refuse if a notes folder is left, and
  take the commit subject, hash and package.json from main. Before, rsync copied the working tree
  (untracked files, uncommitted edits, private notes). The toolbox's local main checkout is still at the old
  commit: pull it before the next export.
- docs/REMOTE.md, the outside-the-home design: Kaleidoscope + Lēsa + your passkey, built on the
  existing Codex Remote Control pieces (passkey sign-in on wip.computer, `link` with a short code
  approved on the phone, the home dialing out to the wip.computer relay, ECDH P-256 + AES-GCM end to
  end). Aptik adds a pinned home key, the home verifying the passkey itself (so the relay doesn't
  decide who you are), per-device grants, Face ID per heater action, and no tunnel. In the pages it's a
  third transport, `remote.js`, beside api.js and virtual.js. The research's notes on weaknesses in the
  current passkey server went to Parker directly, not into any repo.

## 2026-10-15

**Setup's device list is the hub; installing never moves a default; Works With says official or workaround.**
- "Your devices" (setup step 2) lists, per panel, each knob's "Default Knob Target" ("Default Knob N Target"
  with more than one knob), then "Installed on Aptik", then "On your network · not installed on Aptik".
  Tap a device to install it; every install comes back to the list. Hold and drag an installed device
  onto a knob's slot to make it that knob's default. The list polls every panel, so a knob added on the
  panel shows up here.
- Installing never replaces a default: only the first device installed for an empty knob becomes its
  default (`targetEmpty` / `flow.targetUsed` in setup.html); everything after is just installed
  (setup/finish with `knob: null`, in server.py and virtual.js).
- The panel's KNOB TARGET menu (tap the name) has "Install device" under the names.
- Web demo, every device installed: the note sits in a device row and links "install the virtual panel →",
  which closes the phone and opens Run at home like the hero's link. Test added in web_demo_test.py.
- Driver PLUGIN dicts gained `official` (bool) and `api` (one line). Works With shows a green check for an
  official API (Matter) and an amber wrench for a workaround (HomePod, Sonos, Syng, HUUM, Traeger), and
  the third line of each card says which. A preview restart is needed after plugins.py changes.
- The screen gang now uses a 2.9" display that fills the opening (Parker: the 1.9" looked small; "I don't buy
  it that we can't find something that will fit"). Newhaven NHD-2.9-376960AF-ASXP-CTP (Mouser, DigiKey; 376x960,
  touch glass bonded on, ST7701S RGB + FT5426), from its mechanical drawing: picture 27.51 x 68.68 mm,
  outline 32.6 x 78.7 x 3.78. It's taller than the opening, so its glass sits against the back of the plate,
  2 mm behind the front; a black printed border (2.85 mm) fills the opening. Its strap can't use the box screws
  (the display reaches past them) and hangs on the plate screws. The brain is now a separate ESP32-S3 board
  (N16R8) on the bracket's standoffs, fed by the display's ribbon. Colours: plate and knob faces silver gray,
  knob caps gray, the display and every printed screen part black. Searched: Goldenmorning, BuyDisplay,
  Waveshare, LilyGO, Crystalfontz; nothing near 1:2 fits inside the opening; BuyDisplay ER-TFT2.86-1 is the
  same panel class, cheaper. The desk prototype keeps the Waveshare 1.9" board for now (firmware to-do in STATUS).
- Then flush (Parker: "is there a way to make it completely flush?", with a picture of one black glass face):
  the printed border is replaced by 2 mm black cover glass cut to the opening, flush with the knob faces,
  border painted on its back, bonded to the display's touch glass with OCA (no air gap, so touch works;
  the FT5426 may need its sensitivity raised). `print/screen-glass.dxf` is its outline for a laser cutter
  or glass shop. Product: a custom cover-glass touch panel with the border printed on, over a no-touch display.
- Then "it all needs to be able to be milled or easily fabbed and assembled": every made part is now a flat
  profile with straight walls (laser-cut, CNC-milled or printed), with a DXF next to its STL and STEP. The
  screen bracket lost its printed pads and posts: it's a flat 3 mm plate, with bought M2.5 standoffs for the
  ESP32 board and 1 mm foam-tape pads pressing the display forward. The cover is 2 mm smoked acrylic,
  laser-cut, nothing painted (the display's black border hides behind the tint), bonded with an OCA sheet.
- Bug: the device list's green note said "[object PointerEvent]" after Join Network. Join Network, Try Again
  and Find Devices passed scan itself as the click handler, so the click event became the note. They call
  scan() now, deviceList ignores a non-string note, and web_demo_test checks there's no note after Join.
- Empty knob slots show a tiny Aptik (silver plate, its knobs, the black screen; that slot's knob lit).
- QR hint: Parker said it didn't show on scroll. Its rule (fade up once "Make it yours" passes under the
  header) is right and stays; I changed it to "any scroll" by mistake and reverted it. A fresh load, a
  Factory reset and a reload all show it at that point; still to find what his page did differently.
- Panel: tapping the device's name opened KNOB TARGET only on the name itself (Parker: "it really should be
  that area around the Den and HomePod"). Now the name, the line under it, or anywhere in that top band
  (the top 20% of the glass) opens it. e2e taps the line under the name.
- Web demo copy: the final text from airplay-copy (approved by Parker) replaces the hero's paragraphs from
  "Turn down one AirPlay speaker..." to "We believe hardware...": "One knob. One speaker." and "Make it
  yours", exactly as written. Kept on purpose: *considered\** with no footnote, "reach out and touch me."
  in quotes, the single … character. #heroSub is gone; #heroWhat and #yours hold the two blocks (the QR
  hint still keys on #yours).
- Change names shows a code for the iPhone instead of opening the phone by magic (Parker: how would it
  know to open the phone? Scan now; tap by NFC later). New screen rule: screen 'handoff', push
  'handoff-cancel' (5 vector cases). Same look as setup: "Change names", the location, the code, "Scan
  with iPhone"; locally the code is the real names link, in the web demo clicking it stands in for the
  scan. A push, a turn or a minute puts it away; from Settings it goes back to Settings.
- Stuck on the Add Device code: "Install device" on a knob that already had a device kept its code up,
  because installing never changes the default, so no new device ever reached that knob. Now clicking
  (scanning) the code, or a newly installed device, puts it away. Open: Parker wants a new device "on
  the screen immediately, doesn't mean it's default"; asked whether that means it shows until the
  screen sleeps.
- The parts review from "parts" (ai-19), noted and the model fixed; the Adafruit Qualia is an option, not
  the design (Parker: "lets just notate this, and fix the drawings.. not use adafruit yet. make it an
  option"). Model: brass heat-set inserts in the bracket (threads in PETG strip), the strap screws now go
  in from the front under the plate; the backlight driver is its own part; female-to-male jumpers (the
  male end into the terminals); US-made standoffs (Keystone, RAF); each made part says how it's made
  ("process"; "made" replaces "printed" in parts.json, so the acrylic cover isn't called printed; the
  viewer's filter is "Made parts only"). PARTS.md / BUY.md: the US route (DigiKey, SendCutSend), the
  Qualia option and its open pinout check, a pin count (three knobs are short on the DevKitC-1).
  Clash check clean (325 / 528 / 780 pairs). STATUS has the configurable-BOM plan and every parked ask.
- The 3D model now matches the parts we list, from their makers' drawings, all saved in hardware/datasheets
  (Parker: "can we have the 3d model be more accurate to the pieces we are going to offer?", "save all the
  data sheets in the repo"). Bourns PEC11R-4215F-S0024 (the 20 mm shaft would come out of the knob), Kilo
  OEDNI-90 knob, Leviton 80409 plate (115.9 x 114.3 x 6.4), Carlon B225R box (bosses 83.4 apart, about 74
  mm open between them), the DevKitC-1 from its DXF, Harwin standoffs, ASME screw heads. The real parts
  changed the design: the encoder's 7 mm thread was too short behind a 4 mm face, so it now sits in a
  pocket behind a 1.5 mm skin (the encoder bracket is gone); the screen bracket was taller than the box
  opening, so one 68 mm bracket spans the panel, screwed to every strap; the DevKitC-1 has no holes, so it
  plugs into a 44-pin screw-terminal expansion board (Parker's pick, his photo of one) on four standoffs;
  the display's ribbon folds back under the display, through the bracket, into an FPC adapter on foam
  tape, with jumpers to the terminals; Micro-USB, right angle. A pairwise clash check (every part against
  every other, 1/2/3 knobs) is clean. Open: measure the expansion board's holes when one arrives.
- 3D viewer: click a part on the model (or its name) and it lights up blue there and in the list, which
  scrolls to it; a click on empty space clears it, a drag still turns the view (Parker).
- To do, logged in STATUS: CONTRIBUTING.md should produce a plugin that works in the local demo and the
  firmware, with everything needed before the PR (Parker, after trying the Works With prompt).
- Every fastener is in the 3D model and the Build of Materials, with its count (Parker: "the 3d files and BOM
  are missing all the screws, and nuts, bolts"): 2 × #6-32 × 1" per knob (strap to box), 2 × #6-32 × 3/8"
  per gang (plate), the encoder's M7 nut and washer, 4 × M2.5 × 6 (screen bracket to strap), 4 × M2.5 × 5
  (board to standoffs), 4 male-female M2.5 × 16 standoffs threaded into the bracket (its holes now tapped
  size). parts.json entries carry "qty" (a group of screws is one model); the list and the viewer count it.
- Tagline animation off (Parker: "just change the header to: The missing control knob. stop the animation.
  keep it stubbed in. just don't play it."): TAGLINE_TYPES = false in virtual.js; the code stays.
- Parts line now: "Everything to build this panel: one knob and a screen. (Please note, the 3D print files,
  BOM, suppliers, and build guides are WIP and not finalized.)" (Parker's words; counts in words, so two
  knobs, your two panels). The @boomcat note is gone.
- Then Parker: "partner's", not "wife's"; start and end on "The missing control knob."; "erase all too, and
  type all", then "once you get to 'your' just replace: home, partner's iPhone, your iPhone.. then erase all
  and type: The missing control knob." So: knob. → (all) for your home. → (ending) partner's iPhone. →
  (ending) iPhone. → (all) knob., which stays. The last copy line is now "The Work In Progress
  Computer ecosystem is open source… and easy to make yours." (his words; one … as before).
- Tagline typed and rotated like wip.computer's hero (Parker): "The missing control knob for your home." →
  "...for your wife's iPhone." → "...for your iPhone." → "The missing control knob." (stays). Erased back to
  the shared start each time; the site's timings (95 ms typed, 53 ms erased, 2.2 s held) and its caret
  (blink, then a calm pulse). aria-label is the final line; reduced motion shows it at once.
- The intro copy is centred (Parker: "center align, not left justify"). Parts is "Build of Materials"
  (his words). Adding a device no longer jumps the page: when the intro hides, the scroll moves by what
  it removed, so the panel stays put (web_demo checks the tabs don't move).
- The demo bar has a title on its left, "Virtual Aptik" (plain text, part of the bar, the tablist's label),
  and the panel's tab is now "Panel Configurator" (Parker, relayed by airplay-review: "the top bar should
  have a title on the left: Virtual Aptik... then Panel Configurator - Virtual Devices and so on"). He
  said "let's see this... it may not work", then: "I don't like the title... revert back to them all being
  a page... call it Aptik Configurator", then "no, call it Virtual Aptik". So no title, and the panel's
  tab is "Virtual Aptik" again. The black bubble now slides between tabs (apple.com/shop/accessories/all)
  and every page fades in (Parker); reduced motion turns both off.
- Links as on wip.computer (Parker, via airplay-review, from the site's styles.css): plain links inherit
  their colour and fade to .65 on hover; a link in a line of text is #0033ff with a 1px line under it
  (hover #0029cc). One rule in index.html, the same in setup.html and the 3D viewer; the variants are
  gone. Buttons, the hero's link and the footer keep their own. web_demo checks the CONTRIBUTING link.
- Works With: Parker's new lede ("We created Aptik to solve devices for our home and office...") and plugin
  line ("...to make it easy to integrate your devices, and optionally contribute the plugin back"), word for
  word, typos fixed at his OK. The check / wrench icons are gone; each card and each Virtual Devices card has
  the phone's device icon (speaker, sauna, grill, plug, bulb for a dimmer), the same rule as setup.html's
  iconFor. Parts lede: his WIP note with @boomcat linked to x.com/boomcat (typos fixed at his OK).
- Parker's next round: the intro (Try the demo, the copy) goes away once a device is set up and comes back
  after a factory reset (body.home-set-up from the poll); the screen never dims while the phone is open
  (the idle and QR-dim timers wait); the boot plays only for a panel that isn't set up (decided at the
  first poll) or after a factory reset, so a reload of a set-up panel comes up lit; EXIT is "‹ Back"
  everywhere (lists and the code pad). PR #6 merged (b4a58b0) and :8080 restarted from main; main
  merged back into web-demo.
- Setup's device list: a Master Volume row under Installed on Aptik once the home has two or more speakers
  (as on the panel; Parker asked for it). Hold and drag it onto a knob to make Master Volume that knob's
  default (POST /select, speaker master); a knob set to it shows the row in its slot.
- Then row 1 moved up under the hero's copy, with a first tab, Virtual Aptik: the panel itself (QR hint,
  panel, phone, pills), the default (Parker: "I'm trying to consolidate it all"; the panel is hidden on
  the other tabs, which he's fine with). Opening the phone and a Factory reset switch back to it;
  Try the demo too. Theater mode lights row 1 and its open tab, and dims row 2 and the rest (Parker:
  the demo tabs "in the highlighted screen", Works With "in the darkened screen"). Tests click
  Virtual Aptik before using the panel; set_plugged visits Virtual Devices and comes back.
- Tabs split in two rows (Parker: "split into the UI versus the demo"): Virtual Devices, Real-time Log,
  Parts under the panel; Works With, UI/UX Considerations, Run at home below, each row with its own panes
  (showTab works per row). Next: the demo row moves under the hero with a Virtual Aptik tab (the panel).
- Then Parker pasted the final list (from a review that said the old one was wordy and contradicted itself
  on groups): in word for word, curly apostrophes and all. Groupings line gone. The tab name stays
  "UI/UX Considerations" (the review suggested "Opinions"; Parker didn't say). "Grill: temperature and
  off" still differs from the Traeger plugin, which never starts or stops a grill.
- UI/UX Considerations was first only Parker's list, "We have opinions", most important first (my order, he
  asked): not every feature (then a line per device), iPhone-based, the phone by QR code (NFC stubbed),
  one network only (Apple Home away from home), devices on every panel ("- it's magic"), three clicks,
  Master Volume with grouping. His typed lines are word for word; the dictated ones close to his words;
  the first paragraph is my rewrite after he called it lumpy. Looser spacing, 680px measure. Open: the
  grill line says "turn off" but the Traeger plugin never starts or stops a grill (safety).
  Parts: "It follows what you build here." cut (less is more).
- Parker's edits to that copy, on the page: "One knob. One speaker." runs into "Hear the volume, see the
  knob, ..." in one paragraph ("Point Aptik to a speaker's volume." removed); "Make it yours." runs into
  its sentence the same way, with "your Yoder grill" now "a new device we haven't thought of" (he said
  "your Yoder to a new device we haven't thought of"; "grill" went too, since the line reads wrong
  without it); the tagline is "The missing control knob for your home."; the button under the log
  is "Factory reset virtual Aptik" (from his "Factory reset virtual Aptik", read as the label).
- WebKit: run_all was 8 of 12 at ac8e8c9 (WebKit web demo 22/25, flows web 17/35, flows local 9/35;
  airplay-review saw 12/35 alone, so not load). Mostly test timing: right after a tap WebKit is still
  loading the phone's new page, and Playwright's frame.url doesn't follow replaceState there. Tests now
  read location.href inside the frame and wait for the expected address (src_until, fails if it never
  comes). Page: loadPhone() reloads from inside when the iframe's src already equals the target (after
  a retarget the attribute keeps the old URL; setting the same src may not navigate in Safari; not
  confirmed it happened). Then 12 of 12.
- Setup race fixed: a device tap could be lost to the list's 2.5 s refresh, or land on Done (same #next button).

## 2026-10-14

### 15:30 · Setup without the intro; Back buttons; a Parts tab (branch web-demo)

(2026-10-15, under the 14th's heading as before.)

- Setup opens straight on Step 1 (Parker: "wouldn't it just go straight to
  step 1 of 3?"), keeping the little Aptik picture and "Set up your Aptik"
  (Parker), with "Step 1 of 3 · Wi-Fi" and one line on the same screen.
- ‹ Back on step 2 (to Wi-Fi; not when adding a device, which has no Wi-Fi
  step) and step 3 (to the device list). The flow matrix walks both, on web
  and local.
- Parts tab after Works With (Parker: a parts list on the fly, no buy buttons
  yet): built from hardware/models/parts.json, the 3D viewer's own list, for
  the panel's knob count; "To print" (each with its 3D file) and "To get";
  knob parts counted together; follows + / −; "View in 3D" opens the viewer
  at the same count (viewer.html now reads ?knobs=N). Found on the way: the
  CAD script labelled the electrical box "2-gang" at every size; now by gang
  count (model.py and parts.json; the shapes were already right), and the
  plate says its gang count too.
- Bug the new Back test caught: Back while the device scan (or step 3's name
  lookup) was still loading got overridden when it finished, pulling the
  phone back to the list. setup.html now counts screens (show() bumps a view
  number) and a loading screen yields once the user has moved on.
- Parts counts every panel in the home (Parker: "I added a panel and the
  parts list didn't update"): each panel's parts by its knob count, added up
  (plates and boxes by size), refreshed with the pills; "View in 3D" opens at
  the shown panel's count.
- Parker asked whether setup needs the phone at all; answered, nothing built.
- Parts, after Parker's look: groups are "To print or mill" and "To
  purchase"; every row's link is "View in 3D" and opens the viewer with only
  that part (all its copies) on (viewer.html?knobs=N&show=names); the
  viewer's list says Save file (download the STL) for made parts and Buy for
  bought ones (where to buy comes later).
- Back on the phone looks like iOS now (Parker, with an Apple Music
  screenshot: "we should be following Apple UX/UI templates"): a round glass
  button with a chevron, top left above the title, aria-label "Back"; a dark
  variant.
- Parker started testing everything on the web (no new features). First fix,
  the 3D viewer's panel: All on / All off buttons; the website's fonts (the
  system sans, Georgia for the title; Jost dropped); title "Aptik, Model 1"
  (was "Model 01 · Parts"); removed "Wall mockup: …" and "Print files:
  models/print/".
- The 3D model, from Parker's questions: the straps had no openings (the
  encoder's bushing went through solid strap and the screen sat behind it):
  now a round hole on knob straps, a window on the screen strap, a slot for
  the wires. The black acrylic cover is gone (it hid the board's own touch
  glass): the face has a pocket and a 0.8 mm lip framing the glass, and a
  printed screen bracket (posts onto the PCB's corners, screw tabs, USB-C
  opening) holds the board forward. More detail: the board (PCB, ESP32-S3,
  flash, USB-C, battery connector, an 8-pin row; its glass a separate black
  piece marked part_of the board), the encoder's five pins and D shaft, a
  5-wire harness per knob to the board's pins, the USB-C cable. Wires and
  cables export at a coarse mesh (they were 20-40 MB each at full detail;
  all models are 10 MB). Parker asked if CadQuery is the best tool: kept for
  now (code CAD, STEP export); build123d (same kernel, cleaner) is the
  likely next step. docs/images/parts-exploded.png still shows the old
  acrylic: re-render it next.
- The phone's device list is now the hub of setup (Parker): "Your devices"
  with a "{Panel} · Knob N · Default" slot for every knob of every panel
  (this panel first), "Installed on Aptik" (everything installed, on a knob
  or not), "On your network · not installed on Aptik". Tap a device → its
  names → "Install on Aptik" → back to the list with a note, so every device
  can be installed one after another; the first one goes on the scanned knob
  while it's empty. Hold and drag a device onto a knob's slot to make it that
  knob's default (an installed one at once; a new one through its names
  first). Done closes the phone. Panels and knobs added on the page show up
  in the list while it's open. The servers' setup/finish takes knob: null to
  install without a knob. The panel page no longer closes the phone after a
  setup, and an open phone takes a new target knob in place (no reload, so
  the list isn't lost; its address follows). Matter and account installs end
  on the list too. The chip log stays full width after a Factory reset.
  Tests still expect the old flow: updating them next.
- Tests: web demo 24/24 (Parts across + / − and + Add panel), flow matrix
  web 35/35 and local 35/35 (both Back buttons, the scan race), local e2e
  46/46 (tab order with Parts).

### 08:30 · Theater mode, smoother phone, three names, knob + / − (branch web-demo)

(2026-10-15, filed under the 14th's heading as the log has no 15th yet.)

- Theater: with the phone open, the header, the intro and the footer dim (30 %
  black) and the demo stays white, from just above the panel to the footer's
  line. First try dimmed everything but the panel and phone; Parker: the tabs
  and the open tab are part of the demo too. Done as the shadow around a clear
  band over the demo, so it's only a look (clicks still go through).
- The phone slides and fades in while the panel glides over to make room, and
  reverses on ×. One MutationObserver on the phone's 'open' class does it, so
  the ten places that open or close it didn't change.
- Names: the phone shows all three, named: Panel Name, Location Name, Device
  Name, in setup's naming step (the Panel Name left the Wi-Fi step) and in
  Settings → Names (was Name; "Change name" is "Change names"). The location
  follows the Panel Name as it's typed until it's edited. Save keeps the
  Names screen and shows a fading "✓ Saved" instead of a "Renamed to" screen.
  The flow matrix checks it on both versions.
- Open question to Parker: how Names would reach a real phone (QR on the
  panel, NFC tap, or a notification to a paired iPhone); suggested a QR.
- The demo grill is called Backyard (still a Traeger grill, id demo-grill).
- Knob count: Knobs 1 · 2 · 3 left the Settings tab. A faint circle on the
  bottom-right corner of the last knob's insert shows + and − on rollover
  (only + at 1, only − at 3). A first version wired the buttons before they
  were in the page and broke the page's script; caught by a quick check
  before the test run, fixed by wiring them inside the control.
- Parker: the first + / − was "way too big", a 3D bubble the size of a screw.
  Now a small flat icon like the tape measure (thin circle with + or −),
  invisible until you roll over the corner.
- Factory reset moved under the Chip log (from the Virtual Devices row).
- The + / − became a soft filled shape with flat icons on rollover: a circle
  (+) at 1 knob, a horizontal pill (− left, + right) at 2, a circle (−) at 3.
- Tabs reworked (Parker: the Settings tab felt redundant): Virtual Devices
  (first, and every load opens on it; the tab is no longer remembered), Real-
  time Log (three knob cards side by side, a missing knob greyed out; Tap
  iPhone while locked; the chip log; Factory reset), UI/UX Considerations,
  Run at home (web, last). The "{Panel} Settings" tab is gone.
- Pills: "Wall Panel 1 | 1 Knob" (the default name is Wall Panel N now); a
  double-click edits only the name; the count follows + / −. New rule
  knobsLabel() with cases (94 in all).
- Names come from the device, never from the pill. Parker renamed the pill
  to "Test" before setup and got Location Name "Test": the location followed
  the panel's name. Now Location Name = the name the device announces on the
  network (Apple names a HomePod for its room; Sonos for its Sonos room), and
  Device Name = its model (HomePod Mini from pyatv; Sonos model_name from soco,
  new). Demo devices match their cards: Backyard / Traeger grill. Menus show
  location over device name, like the screen. "<Device> in <Location> is
  ready". The flow matrix repeats Parker's order (pill first) on both versions.
- "No device yet" on a knob card is "No device paired yet".
- UI/UX Considerations: Parker thinks it should only cover what's unique (the
  click language), not ordinary UI; noted in UX.md, not rewritten yet.
- Plugins: each driver is a plugin with a PLUGIN dict (name, controls,
  models, connects, status) read by wallvol/plugins.py without importing the
  driver; served as /plugins.json (and /web/plugins.json), written into the
  static build. New tab Plugins (after Real-time Log): a card per plugin and a
  "Make a plugin" prompt to copy. A new driver file shows up by itself; the
  web demo updates when it's rebuilt from main. tests/test_plugins.py checks
  every driver has one.
- Committed at Parker's request while he keeps doing QA, with the full run
  (12 suites) still going; quick checks passed (rules 94/94, unit tests,
  browser checks of each change). Results go in the next entry.
- Parker: opening the phone still felt janky. A frame-by-frame trace (panel
  x, the pills' y, the phone's opacity every frame) found two jumps of about
  35 px: the QR hint line was removed when the phone opened, pulling
  everything up, and the slide started at full speed. Rebuilt: the phone sits
  in a slot whose width and height ease open (in-out curve, 0.7 s), starting
  at the panel's height so the page below moves the whole way, never all at
  once; the phone fades and slides in inside it. The hint keeps its space
  while the phone is open. The trace now shows no step over 25 px a frame.
- In theater mode the top bar is just the top of the page: it scrolls away
  (position: absolute), and pins again when the phone closes.
- Plugin cards: more room (20-22 px padding, 15 px body) and Parker's order:
  name, its models under it, what it controls, how it connects. "Included" is
  a small green check (the tab already says these come with Aptik).
- Bug from Parker's screenshot: the "Make a plugin" prompt read "for my .":
  the <device> placeholder was parsed as an HTML tag. Now "[device name]";
  e2e checks it shows.
- Parker pointed to apple.com/home and /iphone for spacing. Measured there:
  ~372 px tiles, 28 px corners, #f5f5f7, ~30 px padding, 17/25 body, 14 px
  small print. Plugin cards now follow it: two a row, 24 px names.
- "On your network. Your Home's AirPlay password once, if it has one" made
  no sense (Parker). Each plugin's connects line rewritten plainly, e.g.
  "Found on your Wi-Fi. If your Home uses an AirPlay password, setup asks for
  it once." / "Sign in with your HUUM app account."
- Card wording from Parker: "The volume of one HomePod or group", "… one Syng
  Cell (or a group)", "… one Sonos or group"; "Traeger" (not "Traeger
  grill"); the Traeger card no longer says the panel never starts or stops
  it (it still never does). Open: "group" vs CONTRIBUTING's "this speaker
  only, never the whole group" for drivers (asked Parker which he means).
- The Plugins tab is called "Works With" (Parker); "plugin" stays for the
  "Make a plugin" part, for people who build them.
- Works With's opening line is a call to action (Parker): "Aptik works with
  these today. Have something else? Design your own: each device is a small
  plugin.", then a "Make a plugin ↓" button (scrolls to the prompt) and "The
  plugins on GitHub →" (wallvol/drivers). The prompt section links
  CONTRIBUTING.md on GitHub.
- Virtual Devices cards spaced like the Works With tiles (Parker): #f5f5f7,
  22 px corners, 22 px padding, 18 px names, more room between lines; still
  four a row.
- Three clicks open the MENU from any screen (Parker), the setup code and the
  Add Device code included; only a locked panel keeps them for its code.
  panel-logic: push() counts clicks on setup codes too, screen() puts an open
  menu first; the page's menu-mode class now follows screen(). On a new panel
  the MENU hides Lock panel, and "+ Add device" goes back to its setup code.
- One tap on the main screen (knob push or the glass) wakes it, and once it's
  been awake a moment (800 ms) dims it again (Parker). Rule tap() with cases
  (105 in all). Setup codes and menus wait for input and don't dim this way.
- Factory reset (and Reset {panel}) replays the boot sequence, like a reboot,
  and closes the phone. web_demo checks the boot shows and clears.
- "The plugins on GitHub" link removed from Works With (Parker).
- Bugs found by the run: the phone's slot animation added a tracking class to
  #phone, and tests compare its classes exactly; it's a data attribute now.
  A test aimed at the sauna's button while the panel was still sliding back
  after the phone closed; it waits for the slide now.
- Audit (a subagent): STATUS's Firmware to-do rewritten as a list by area,
  every panel rule pointing at its cases, a "not firmware" list for the
  page-only parts; firmware/README notes what the demo has moved on to. Local
  vs web: no mismatches in the server code paths. Fixed what it flagged:
  POST /knobs with a bad count is a 400, not a 500; two stale comments.
- Parker: plugins should be a self-improving loop: you ask, your AI makes it,
  it's approved and shipped with nothing for you to do; with checks, and
  Kaleidoscope's iOS app as the permission layer ("almost like OpenClaw").
  Written up in docs/SELF_IMPROVING.md: the loop, what exists (driver
  interface, PLUGIN dicts, Works With from plugins.json, tests, simulators,
  airplay-review, PR-only main, Auto Update), nine steps to build (an
  enforceable manifest, a plugin test kit, simulators per kind, CI, an
  automatic reviewer, auto-merge for plugin-only PRs, shipping, Kaleidoscope
  permissions, the ask in the product), guardrails, open questions. First
  decision: where plugins run.
- Decided (Parker): it all runs on the panel's ESP32, not a phone or a core;
  the phone only when something needs a permission; and a microphone on the
  panel ("change the font to Helvetica" by voice). Proposed in the doc:
  plugins as WebAssembly modules in a runtime in the firmware (WAMR on the
  ESP32-S3): sandboxed, installed over Wi-Fi, manifest enforced by the chip;
  an I2S mic + ESP-SR wake word. The Python drivers stay as the reference.
- Parker: not locked down like the iPhone; be very clear with the user
  instead. Three paths: Verified (WIP-tested and signed, the default),
  Community (passed the automatic loop), Yours (anything you add, firmware
  included; on you, not WIP). Stepping off Verified shows in plain words what
  could happen; then it's your call. The sandbox, disclosure from the
  manifest, Kaleidoscope for choosing and undoing, and Factory reset to
  Verified hold on every path. The doc's lock-down wording is gone.
- Parker asked how the links between devices are secured. Honest state, per
  link, in SECURITY.md: panel ↔ panel sync doesn't exist as a protocol yet;
  phone ↔ panel is plain HTTP on --lan; HomePod and Matter are encrypted by
  their own protocols; Sonos and Syng have no authentication (vendor design);
  secrets are plain files. Plan: device identity on the chip, a home group
  with certificates from the phone, mutually authenticated encryption, signed
  sync, encrypted storage.
- Parker: a way to power and set up several panels at the kitchen table
  before installing, like a Eurorack case. hardware/BENCH.md: a desktop rack,
  one USB-C PD brick, a low-voltage bus, USB-C or pogo-pin slots, setup on the
  stand, then into the wall already configured.
- The full run after tap-to-dim found: a real bug (the first tap of the
  °F / °C double tap dimmed the screen, so the second missed: taps on the
  temperature now only keep it lit), and tests that tapped an already-awake
  screen to "wake" it (e2e: wake_screen() taps only when it's asleep); the
  local flow matrix looked for Plug them all in on the Real-time Log tab after
  Factory reset moved there. Two test runs had also overlapped on the same
  ports, which explained the rest; reran alone.
- Security plan sent to airplay-review for review (94db469, plus the
  self-improving and bench docs).
- airplay-review's findings (no blockers; today's facts checked against the
  code), all folded in: the lock isn't a security boundary today (any token
  holder can unlock via POST /lock, and setup routes hand out the unlock key);
  joining needs an authenticated first contact (one-time code + key
  fingerprint in the QR, SPAKE2+, optional WIP attestation; BLE provisioning
  with security 2); per-panel credentials so removal revokes them and sync
  never copies secrets; the AirPlay password belongs on the phone; the
  "Yours" path vs secure boot is an open decision; the Syng row was wrong
  (wss with checks off: pin its certificate); ESP32-S3 key storage (DS is RSA
  only; secure element option) and a release checklist; missing links
  (OTA, provisioning, BLE, the AI loop, mDNS spoofing, the bridge); the QR
  token; replay (versioned signed sync, lockout across restarts); a second
  admin and recovery key; plugin secrets, mDNS-bound manifests, CPU limits,
  heater limits in firmware, voice prompt injection; BENCH: the stand never
  carries trust. Recommendation adopted in the doc: make panels Matter
  devices. Code now: the QR token is taken out of the address bar after load
  (kept in the tab's sessionStorage so a reload works).
- Full run, alone: rules 105, all unit tests, web demo 23/23 in both engines;
  one check failed in each flow / e2e suite, both from the 0.7 s slide after
  the phone closes (a test aimed at a peek's edge or a screw mid-slide).
  Tests now wait for the slide; flows (web) 35/35 and local e2e 46/46.
- airplay-review approved 20ea703 (docs and api.js) and found the deeper
  cause of the two flaky checks: scroll position (sc.click() scrolled the
  screw into view after its box was measured; mouse.click on a peek doesn't
  scroll). Both now scroll into view before measuring. run_all.py: ports are
  defaults and ports already in the environment win (a reviewer's run no
  longer collides), while the browser per pass stays forced. Wording: the
  token leaves the address bar and the tab's back / forward entry, not the
  browser's global history.
- Full run on 88846de: 12 of 12 suites pass in Chromium and WebKit (rules 105,
  unit tests, web demo 23, flow matrix web 35 and local 35, local e2e 46).
  Open: the lock bypass in the prototype API (airplay-review's #1), waiting
  on Parker.
- airplay-review approved 88846de; under load (two runs at once) WebKit's
  flow matrix flaked on three checks. Sturdier: Plugged in boxes go through
  set_plugged() (set, retry a missed click, wait for the card), Continue on
  the setup intro gets 20 s, Add Device after Hello gets 8 s. Both WebKit
  flow matrices, run side by side: 35/35 each.
- airplay-review approved dc113bc and found the product race behind the
  Plugged in flake: the once-a-second demo poll could flip a box back for up
  to a second if it started before the click. The box now isn't rewritten
  while its change is on its way (data-busy). web demo 23/23.

### 21:45 · The flow matrix runs on both versions; QR hint follows "Make it yours" (branch web-demo)

- Parker: "are we making sure that every update to the web is also being
  applied to local?" The page, the phone's setup page and the rules are the
  same files for both; the server is written twice (server.py for local,
  virtual.js for the web demo). The 43 local e2e checks didn't cover the flow
  matrix, which only ran on the web demo. Now tests/flows_test.py --local runs
  the same 34 flows against server.py (its own server, throwaway settings,
  ports 8198 / 5698), reading state through /api instead of the web demo's
  internals. run_all.py runs both, in both engines: 11 suites.
- Local differences the test allows for: the phone's page is /setup (not
  setup.html), and after a Factory reset the demo devices start unplugged.
- The QR hint ("Click the QR code...") fades up once "Make it yours" passes
  under the header and away when it comes back down (locally, where there's
  no Make it yours, the hero's text). Before, it showed after any 40px of
  scroll.
- Size moved out of {Panel} Settings. Parker: "it feels like it's out of
  place in the panel settings... almost like a hidden Easter egg on the left
  side of the panel", with a small tape-measure icon. Now a faint tape measure
  sits left of the panel (under its left corner on a phone) and opens − / +,
  Actual size… (with the credit-card outline) and Reset in a small pop-up; a
  click elsewhere or Esc closes it. e2e checks it. Parker kept the hand-drawn
  tape icon ("keep the measure you used. I like it."), even for a later move
  to lucide icons.
- The stack: Parker pointed to the agreed WIP web stack (Next.js + React +
  Tailwind, shadcn/Radix, lucide)
  and said LUME is deprecated: the live wip.computer look is current. Plan:
  port the page to that stack after PR #6 merges; the local server stays
  Python (pyatv, soco).
- Docs audit ("make sure all the github docs are current"): README, AGENTS,
  SECURITY, CONTRIBUTING, STATUS, UX and PRODUCT_PLAN brought up to date
  (location / model on the screen, Aptik Panel N, Size behind the tape, dim
  30 %, 11 test suites, the new hero). It found that setup's last step took
  the typed device name without stripping control characters (and a
  non-string name was a 500): now cleaned like a rename, in server.py and
  virtual.js. The firmware's menu, log line and comments say Aptik Model 1
  instead of "Wall Volume Panel".
- README images re-rendered (tools/render_images.py brought up to date: DEN
  over HOMEPOD, "Hello." with the dotted setup code drawn by the page's own
  drawCode(), Den / Sauna / Outside Light, "Aptik, Model 1"). The locked
  screen's "OR TAP IPHONE" is clipped at the frame's edge, as it was before.
- Full run: 11 of 11 suites pass (flow matrix 34/34 on web and local, local
  e2e 44/44, web demo 21/21, in Chromium and WebKit).

### 21:15 · Location on the screen; Reset forgets the name; hero copy (branch web-demo)

(Clock note: the headings below for this evening ran about three hours ahead
of the real time; the commits' own times are right.)

- Testing on /local: a panel named "Den" ("Where is this panel?") showed
  HOMEPOD MINI / HOMEPOD. Cause: a HomePod mini's default network name is
  "HomePod Mini", the screen's top line was the device's name, nothing passed
  the panel's location to the device, and real devices had no model, so the
  second line was the generic driver label. Now: setup's naming step has Name
  and Location, and Location starts as the panel's "Where is this panel?" (or
  the location the device already has); the screen shows Location, then the
  model; discovery stores a HomePod's model (pyatv model_str, "HomePod Mini").
  A device set up before this keeps no location until it's set up or renamed
  again.
- Reset {panel} now also forgets the panel's name (setup asks again), and the
  page marks the panel not set up the moment the reset returns.
- Factory reset race found with a trace: a tap on the code while the new panel
  loaded went to the set-up-panel path, because selectPanel assumed
  `configured: true` until its poll landed. It now takes it from the panel
  list it already has. flows_test had 11 failures from this.
- Hero: "Aptik, Model 1" (comma kept), *The missing control knob.*, then the
  two buttons right under it, then the copy left-aligned in one 680px column
  at wip.computer's letter size (17px), all one size. Parker asked whether I
  liked the copy; I suggested tightening it, and he took the tightened version
  with "dimmer" for "light" and no "plug": the hook stands alone, "even a
  sauna" replaces "or other supported device", "Ask your AI to add it"
  replaces "Add a driver", and the close is "We believe hardware should be as
  easy to change as software: beautifully made, fully open, and yours."
- The Settings → Name e2e check now expects the screen to keep the location
  (SAUNA) after renaming the sauna: name and location are separate.

### 23:30 · Rules module; Reset / Factory reset placement (branch web-demo)

- Parker: "build everything you think should be built so... it's always
  going to work for the firmware and for the logic here." The panel's rules
  moved to wallvol/web/panel-logic.js with 91 shared cases
  (tests/vectors/panel_logic.json), a Node unit test and tests/run_all.py
  (c443d3c). The firmware's C port is to run the same cases.
- Preview broke ("borked... not animated"): the page loads panel-logic.js,
  but the preview server was started before its route existed. Restarted;
  rule kept: restart the preview whenever server code changes.
- Reset buttons, at Parker's direction: per-panel factory reset is a pill
  "Reset {panel}" after "− Remove {panel}" (only once that panel is set up),
  both set a little apart from "+ Add panel"; "Start over as a new user" is
  now "Factory reset" in the Virtual Devices tab, next to Plug them all in.
  (An attempt to remove the per-panel reset was stopped: "No no no that's
  not what I said.")
- airplay-review approved a38f8d5; asked this session to stop `pkill -f` on
  test names (it killed the reviewer's runs on a shared machine). Now only
  own ports / PIDs. Its notes: QR margin (code now 80% of its box, still
  decodes at 1x and 2x); sprites.png from /local fails quietly offline
  (a CSS background), left as is.

### 22:45 · Second knob fix; all docs updated (branch web-demo)

- Parker: with two knobs, pushing knob 2 (no device) "just sets up what is
  on knob 1 automatically. it shouldn't do that. it should always show
  [Add Device / KNOB 2 / code] until you add a device", and "this stays
  here if I have set up den previously" (the phone said "Den is ready", the
  panel stayed on Add Device; clicking the knob then showed Den).
  Causes: a push on an empty knob opened the device menu; tapping its code
  didn't open setup; and an already-open phone kept its old setup page
  (knob 1), so picking Den set up knob 1 again. Fixed: an empty knob shows
  Add Device and its code (a push only wakes it; three clicks still open the
  menu); tapping the code opens setup for that knob; an open phone reloads
  when it's showing another knob's setup; finishing setup on the knob
  you're on counts as new (the phone closes, the panel shows it).
- New web_demo_test check: a second knob shows Add Device until set up, a
  push doesn't assign, its code opens setup with knob=1, and picking a
  device already on knob 1 puts it on knob 2. Parker asked whether we can
  test more ("there are things breaking"): this flow wasn't covered.
- Docs: every page reviewed and updated for today's work (README, AGENTS,
  SECURITY, STATUS, UX, APPLE, PRODUCT_PLAN, HANDOFF note, hardware
  BUY/PARTS, firmware README): Aptik Model 1, /local and /web/, the setup
  screen, tabs, panels, Virtual Devices, the pairing-pattern and web-app
  notes in APPLE.md, and the firmware to-do.
- Tests: e2e 43, web_demo_test 21, all passing in Chromium and WebKit.

### 22:00 · The setup screen comes alive; per-knob status; small renames (branch web-demo)

- Boot: on page load the screen shows the WIP logo sprite (the site's own
  sprites.png) cycling white on black, 8 frames at 0.45 s, then a 1 s fade
  ("much slower" than the first try). The setup code dims after 10 s
  untouched; the knob or the screen wakes it.
- "Set Up" became "Hello." cycling through 26 languages ("rotate through all
  languages"), with "Scan with iPhone" translated alongside (English where
  we weren't sure of the wording: Hawaiian, Māori). Each stays ~7 s, pulses
  up as it arrives, every third is English. No all-caps; the title and the
  hint sit the same distance from the top and bottom edges.
- The setup code: tried a guilloche rosette (Parker: "RAD"), then made it
  scannable. A QR on a white badge in the rosette was "ick"; Apple's own
  pairing pattern (Watch, Quick Start) is a custom code only Apple's app
  reads (Apple Platform Security). Landed on a real QR drawn as light round
  dots with rounded corner markers on the black screen, no rosette ("this
  qr code is better.. remove the engraving"), centred just above the middle.
  zxing-cpp decodes it locally and on the web at 1x and 2x; that iPhone
  Camera reads light-on-dark codes isn't documented: Parker to confirm by
  scanning. Web demo: the code opens the demo on the phone (a phone can't
  reach the panel on your computer); locally it opens setup (--lan).
- Names: "Aptik Model 1" replaces "Wall Volume Panel" on the phone screens,
  unlock screens and chip log (pairing.py's HomePod name and the Matter
  fabric label are unchanged: they touch real devices, asked Parker).
  "Set up your Aptik". "For knob 1 on Panel 1" (the panel's real name).
  Panels default to "Panel N". The first tab is "{panel name} Settings".
- "− Remove {panel name}" sits beside "+ Add panel" (gone from the tab).
- Status: a column per knob (Knob N on top; Device, Controls, Last command,
  each knob's own); Size at the bottom of the tab.
- Brightness / Dim Brightness: tap or slide on the bar, like the level bar
  ("should work on touch. just like the temp").

### 20:30 · Several panels you can see; switching you can feel (branch web-demo)

- Parker: "we need some sort of indicator that there are multiple physical
  panels". The panel pills moved out of the Panel Creator tab to right under
  the panel. With 2+ panels the next one or two peek out behind the plate on
  the right as rounded plates ("the panels should be clickable too", "should
  have rounded edges.. this is cool!"): hover brightens one a little, click
  switches to it.
- The first switch animation (slide + fade) looked "wonky... like a bug":
  fading the plate made it a stacking context, so the plates behind jumped
  in front of it mid-animation. Now the plates behind live in a wrapper
  beside the plate (.plate-wrap), and a switch is a 300 ms dip to 90% and
  back, plus the screw slots turning 15° left and back ("when it switches,
  turn the screws 15 deg left then back"), run after the switch's poll
  because a new knob count rebuilds the screws.
- Header: "Open source on GitHub" is the same small blue pill as the site's
  "Demo Kaleidoscope", in the same place, with the same ↗.
- Web intro: "A virtual Aptik Model 1: the panel's real software on
  simulated hardware, with virtual devices." (Parker's draft said
  "virtualizing the panel's real hardware"; the hardware is simulated, the
  software is real.)
- Copy trims at Parker's direction: Demo devices text, hero intro, Chip log
  ("ESP32 output log."), tab names (Panel Creator, Virtual Devices, UI/UX
  Considerations), the hero link ("Use virtual panel with your real
  devices"), "Everything is on GitHub." on its own line. "Try the demo"
  lands with the QR hint just under the header.
- Open questions for Parker: rename "Start over as a new user" to "Reset
  demo" on the web and drop it locally; whether the local version's demo
  devices should start plugged in too; one name ("virtual devices")
  everywhere.

### 19:30 · A landing page; panel names; tabs without folds (branch web-demo)

- Parker: "redesign this page so it looks far more like a landing page",
  "use the same font sizes that I have on WIP.computer", title on two lines
  ("Aptik Model 1", then "Web Demo" smaller and not bold), a GitHub link at
  the top, a better intro, and the QR hint as one line above the panel with
  the arrow on the right. The More tab (folds inside a tab) "doesn't make any
  sense design wise".
- Now: header with "Open source on GitHub" on the right; a hero (Georgia
  headline, italic "Local Demo" / "Web Demo", the site's 18 px intro; the web
  demo adds "Try the demo ↓" and "Run it on your home network →"); the QR
  hint above the panel on both versions, its arrow measured to sit over the
  code; tabs Panel · Demo devices · How to use · (web) Run at home · Chip log,
  no folds; text at the site's sizes (17 px body, 20-24 px headings, 14-16 px
  controls). Demo devices copy rewritten.
- Double-click a panel's pill to rename it (POST /api/panels/{pid}/name,
  stored as the panel's "name"; empty goes back to its rooms). The pills no
  longer redraw while you type.
- Mishap: removing the old fold code cut the start of the chip log's poll
  function too, so the page script didn't parse and the preview broke ("it's
  completely broken"). Restored from the last commit; the script is now
  checked with node --check before testing.
- Then: the QR hint centred above the panel, fading up once you scroll
  ("only show ... once we scroll down.. eg. fade up"); "Virtual" instead of
  "Pretend" in all copy ("can only simulate" for the chip log's (sim)); and
  in the web demo all 8 demo devices start plugged in ("have all the demo
  devices on by default"; storage key v4). The local version still starts
  them unplugged: asked Parker whether it should change too.
- Tests: e2e 42 (title, QR hint, header GitHub link, panel rename, tabs),
  web_demo_test 15 (hero, hint arrow over the code, Run at home tab), both in
  Chromium and WebKit.

### 18:30 · wip.computer look; Aptik Model 1; tabs (branch web-demo)

- Parker, on the page: "Aptik Model 1 - Web Demo" (the product's name), the
  wip.computer header (logo sprite + WORK IN PROGRESS, frosted once
  scrolled, without its "Demo Kaleidoscope" button), its text style, footer
  and white background, on both /local and /web/. The title uses the site's
  headline type (Georgia, second half italic). The 3D parts link left the
  caption (the screws still lead there).
- New intro on /web/: a virtual setup of the real software, and "download
  the version that runs on a computer on your home network". "Run it on your
  home network" is a fold, closed at first; the intro's link opens it.
- A blue arrow and "Click the QR code to simulate scanning it with your
  phone" on /web/ while the panel waits for setup.
- Tabs under the panel: Panel (panels, size, knobs, reset, status), Demo
  devices, More (run at home, how to use, ESP32 log); remembered per
  browser.
- The preview bar is part of the page now (it scrolls away).
- Commits now carry the agent-signing lines from Parker's agent-signing
  write-up (Agent / On-Behalf-Of / Session).
- WebKit: a reload in the new tabs check cut off a log poll, reported as a
  page error even though it's caught; e2e ignores that one message for
  /api/ requests. 41 e2e checks, 15 web checks.

### 17:30 · One working branch; /local and /web/; review fixes (branch web-demo)

- Parker: "I don't want there to be like a ton of feature branches... it's
  all spread apart like it's like multiple developers." The preview of
  web-demo didn't have knob-hover's screw fix, so he thought work was lost.
  knob-hover and hardware-first are merged into web-demo (which already had
  uv-switch); PR #6 now carries all of today's work and #3, #4, #5 close in
  its favour. From now on: one working branch at a time (AGENTS.md).
- Parker: the main checkout must always be on main (he browses it and adds
  files there). It is; all coding is in .worktrees/.
- Parker: "there should be... /web /local in the URL... so I'm able to know
  what I'm looking at." The server now serves the real thing at /local (/
  redirects there, keeping the query) and the web demo at /web/, built on
  the fly by the new wallvol/webdemo.py (also used by
  tools/build_web_demo.py, so the two can't drift). /web/ never gets the API
  token, and virtual.js keeps its browser storage under "wallvol.web.*" so
  on the same address it can't touch the real panel's settings or the
  iPhone's unlock key. The viewer's "‹ Panel demo" link goes to /local.
- WALLVOL_PREVIEW="branch <name>" puts an orange PREVIEW bar on both pages.
  Previews run on :8081 from the working branch with their own settings
  folder; :8080 always runs main.
- airplay-review passed #3-#6. Fixed here from its notes: the web page's
  "Or by hand" says uv, not "Python 3.11"; AGENTS.md's worktree text no
  longer contradicts itself (uv sync, never symlink .venv; the exact
  node_modules symlink, ../../../../wallvol/matter/node_modules from
  .worktrees/<b>/wallvol/matter); SRI integrity hashes on qrcodejs and on
  three.js and its two addons (import map "integrity"); /api/demo/* answers
  400, not 500, to a body that isn't JSON; the uv entry notes pyee moved to
  14.0.0.
- Parker: "Call Living Room: Den. Call Den: Studio." The demo HomePod is now
  Den (demo-den) and the demo Syng is Studio (demo-studio), in sim.py and
  virtual.js; the web demo's storage key went to v3 so a saved home with the
  old ids starts fresh.
- Parker: "make all the text copy and pasteable" and "have the demo load at
  78%". The page no longer sets user-select: none on the body, only on the
  panel + phone (.stage) and the size bar, so drags never highlight text.
  The panel opens at 78% (the % still counts from the old default, 1.75x).
- airplay-review approved 32d3e4f; one WebKit flake (1 in 3): leaving for the
  3D viewer cut off a /api/demo poll and WebKit reported it as a page error.
  The demo poll now stops on pagehide and aborts the request in flight
  (restarts on a back-forward cache return). e2e 39/39 and web_demo_test
  14/14 in Chromium and WebKit after that.
- airplay-review approved 84dc5c8; the WebKit flake moved to the other
  polls (poll, pollLog). Now one AbortController covers all three polls:
  pagehide stops their timers and aborts what's in flight; a back-forward
  cache return starts them again. WebKit e2e 39/39 three runs in a row.
- Tests: e2e 39/39 (new: /web/ beside /local, no token, separate storage;
  screws return to /local), web_demo_test 14/14, test_security ok.

### 16:00 · Demo devices start unplugged; web and home versions share them (branch web-demo)

- Parker, looking at the first web demo: the sample home's devices, the
  "Virtual home" cards and the phone's scan list were three different lists.
  "none of these should be plugged in, and when you set it up, if you want to
  plug it in, these show up"; "it should show what is on the network... if you
  don't have anything on the network you can install these"; "the website
  needs to say download this... and run on your home network", with "the
  prompt to give to your agent". And: "you're gonna need to test both".
- One list of demo devices for both versions (wallvol/drivers/sim.py DEVICES,
  mirrored in virtual.js DEMO): Living Room (HomePod), Kitchen (HomePod mini),
  Den (Syng), Bedroom (Sonos), Sauna (HUUM), Grill (Traeger), Outside Light
  (Matter plug), Kitchen Lights (Matter dimmer). Ids are `demo-...` and hosts
  `demo:...`, so they never collide with a real speaker of the same name; the
  model is shown as the brand. They replace the old "(demo)" sim devices
  (entries set up from that list, host `sim:...`, keep working).
- Every demo device starts unplugged. Plugging one in (the new "Demo devices"
  section under the panel, or "Plug in the demo devices" in setup's list) puts
  it on the network, so the scan finds it next to real devices; unplugging
  drops it, and panels using it go OFFLINE until it's back. Server: GET
  /api/demo, POST /api/demo/{id|all} {plugged}; the plugged set is saved in
  config.json (household.demo_plugged); Start over unplugs them all.
- Setup's list is now only what's on the network (no "Show demo devices"), plus
  "Scan again", and it no longer dead-ends on "No devices found": Matter, HUUM
  and Traeger stay reachable. The web version hides those three (no codes or
  logins on a public page) and says the web page can't see your network.
- Web version: no preloaded sample home (storage key bumped to v2). The
  "Virtual home" cards moved into index.html as "Demo devices" (both
  versions). New "Run it on your home network" section: the clone + ./run.sh
  steps and a prompt to paste into a coding agent, written so it doesn't read
  like a prompt injection (the user's own voice, asks the agent to read
  README and AGENTS.md, explain, and wait for OK; the Copy button copies
  exactly the text shown).
- Fixed on the way: plugging a device in refreshed the panel with poll(true),
  which on a panel that isn't set up yet clears it and closes the phone
  mid-setup. Now a plain poll().
- Parker wants uv: this branch merged uv-switch (so it has its own .venv via
  `uv sync`; the old .venv symlink to main's is gone). PR order: uv-switch
  first.
- Tests: web_demo_test 14/14 in Chromium and WebKit (new flow); the local
  e2e 36/36 in Chromium with the new demo-device checks (plug in from setup,
  unplug → OFFLINE → back).
- Parker: "I should only ever be looking at main." The :8080 demo now runs
  from the main checkout (it ran from the knob-hover worktree), and the :8090
  preview of an old web-demo build is stopped. Branch work reaches him
  through PRs; he sees it live after merge.
- Parker, with both open on one computer: "I don't know which one if I'm
  looking at the web or... my local version". The caption now starts with
  the version: "Local demo · on your network · your real speakers" and "Web
  demo · in your browser · demo devices only". Both tests check it.
- Open question for Parker: in the web demo, scanning the panel's QR code
  with a real phone can't work (127.0.0.1 locally; on wip.computer the phone
  gets its own separate pretend home, and there's no server to link them).
  Options: a "Click to set up" label instead of a QR, or a QR page that
  says to click the code on the computer.

### 10:30 · Web demo for wip.computer (branch web-demo)

- Parker: "make a web demo that shows the software running on wip.computer...
  a homepod, syngs, sauna, etc... as virtual devices that you can turn on and
  off. essentially a demo of the demo." He chose "in the browser"; the URL is
  decided at deploy.
- wip.computer is static HTML served from a VPS, so the demo is static too. `wallvol/web/virtual.js`
  replaces api.js and answers all 29 API routes in the browser, mirroring
  server.py (same responses, same chip log). The pages run unchanged except
  setup.html, which in the web demo never shows email / password fields
  (HUUM, Traeger connect a virtual account), asks no AirPlay password, and
  pre-fills a Matter code. The phone iframe uses the panel page's home
  (window.parent), and the home is kept in localStorage.
- A first visit gets a set-up sample home (HomePod, Syng, HUUM, Matter plug),
  so the knob works at once; Start over shows setup like a buyer. Below the
  panel, "Virtual home" cards show each device reacting, with "Plugged in"
  (untick: OFFLINE on the panel, then it reconnects).
- `tools/build_web_demo.py` makes dist/web-demo/ (57 files, 4.8 MB with the 3D
  viewer and models), relative links only; it fails on any absolute link
  left. `tests/web_demo_test.py`: 13 checks in Chromium and WebKit, including
  "no /api request left the page". The local e2e still 35/35.
- Fixed on the way (local demo too): after a setup, the panel closes the
  phone 2.5 s later; a phone reopened inside that window got shut. The
  pending close is now cancelled when the phone opens.
- Mishap: `uv run` in this worktree (based on main, which isn't on uv yet,
  with .venv symlinked to the main one) re-pointed the main .venv's editable
  wallvol at this worktree. Put back with pip install -e of the main checkout;
  the :8080 demo was unaffected (it runs with PYTHONPATH). uv-switch avoids
  this by giving each worktree its own .venv.

### 09:30 · Plan: hardware first

- An outside read of the repo: the idea is well grounded, but the risk is
  the jump to a reliable wall device (firmware never run on a board, HomePod
  on the chip not started). Parker agreed: "ok yes. do that".
- docs/STATUS.md "Plan: hardware first" replaces "Next": order the parts,
  bring up the board, one knob → one Sonos with measured pass criteria, and a
  HomePod protocol spike in C in parallel, time-boxed, with a decision point
  (Linux module, hub, or Sonos / Syng first). The demo slows down to fixes.
- Same review said the browser test "could not start its temporary server";
  that was its read-only sandbox (the test starts a server and scans the
  network). It passed 35/35 on main today, Chromium and WebKit.

### 08:30 · Private repo, notes folders, public repo

- Working copies live in the private working repo before reviewed snapshots
  are published to `wipcomputer/wip-aptik-model-01`.
- Parker wants a public `wipcomputer/wip-aptik-model-01` (MIT), like his other
  repos. Going forward each repo keeps separate public and private notes folders.
  Neither is published; a future `ai-public/` would be. All
  docs stay in `docs/` and are public.
- The public repo is a copy of `main` without private notes folders and
  anything in `.gitignore`, as one fresh commit (no history, so the
  retired Matter keys in the private history stay private). It's done by hand
  for now: `deploy-public` leaves out `ai/` but not private notes folders.
  `CLAUDE.md` stays public (it only points Claude Code at AGENTS.md).
- Before publishing: moved one company-account detail out of docs/APPLE.md
  into private notes (Parker's call), and SECURITY.md now says the
  old commits exist only in the private repo.

### 08:00 · Python via uv (branch uv-switch)

- Parker: "yes update to uv please". `pyproject.toml` has a `dev` dependency
  group (Playwright) and `uv.lock` pins all 40 packages, the same versions
  the pip-built .venv had (except pyee, 14.0.0 now, was 13.0.1). requirements.txt / requirements-dev.txt are gone.
- `run.sh` checks uv is installed (says how to get it), then
  `uv run --no-dev python -m wallvol --home . "$@"`. Not `uv run wallvol`:
  with a `wallvol/` folder in the repo root, uv runs the folder as a script
  and the relative import fails.
- e2e starts its server with `sys.executable -m wallvol`, so it uses whatever
  venv `uv run` picked (no hard-coded `.venv/bin/wallvol`).
- Worktrees: each runs `uv sync` for its own .venv (seconds, from uv's
  cache), so no PYTHONPATH trick is needed; only Matter's node_modules is
  symlinked. CAD: `uv run --no-project --python 3.13 --with cadquery …`.
- Checked: test_huum, test_security, e2e 35/35 Chromium + WebKit through
  `uv run`; run.sh serves on a spare port; the no-uv message. uv here is
  0.5.7 (Dec 2024); it works, `brew upgrade uv` is optional.

## Where things stand (end of 2026-10-13)

- **Proven on real speakers:** per-speaker volume from a third device while an
  iPhone AirPlays, for Sonos, HomePod (with or without an AirPlay password) and
  Syng. See [FINDINGS.md](FINDINGS.md).
- **Web prototype** (`wallvol`): a live, installable demo of the panel that
  drives the real speakers, with setup, multi-panel homes, up to three knobs
  per panel, device kinds and simulated whole-house devices.
- **Firmware** (`firmware/`): ESP-IDF project for the Waveshare
  ESP32-S3-Touch-LCD-1.9 that **builds**: screen, touch, knobs, Wi-Fi, panel
  behaviour, Sonos and Syng drivers. Nothing has run on hardware yet (no board
  yet; pins unverified). HomePod, the Devices menu and BLE setup still to do.
- **Hardware:** parts list and where to buy; 3D-printable parts (CadQuery) and
  a 3D viewer in progress.
- **Open product questions:** see [STATUS.md](STATUS.md) and
  [PRODUCT_PLAN.md](PRODUCT_PLAN.md).

---

## 2026-10-13

### 02:10 · No lines on the screen; Change name under the names

- Parker (through airplay-review): "let's not use lines... a 5% shade of
  white for the background, and highlighted text (as it is now)". The menu
  highlight was a white outline box; the keypad's was an outline ring. Both
  are now bright text on a white 5% rectangle (keypad keys lose their grey
  circles, unlit keys are dimmed text like menu items).
- Parker: "Change name" belongs in the list that opens when you tap the name
  at the top, "in its own section under the names, space it down a little...
  so it's not in the names + master list". It sits after the names, set apart
  by space (no divider), and opens the iPhone rename for the device shown;
  the panel goes back to the main screen. Hidden for Master Volume.
- e2e 36/36 in Chromium and WebKit (new check: the item has its own section,
  the highlight has no outline, and it opens the rename on the phone).
- Worktrees now go in `.worktrees/<branch>` inside the repo (gitignored),
  not sibling folders like `airplay-manual-vol-hover` (Parker found two
  folders side by side confusing). Rule in AGENTS.md.
- Session names changed: this coder is airplay-coder, the reviewer is
  airplay-review.

### 01:10 · Screws just turn; viewer links back; WebKit e2e

- Parker: the screws looked like they unscrewed off centre and the third
  click spun and spun. Now only the slot turns (turning the whole head turned
  its shadow and highlight, which wobbled), 60° on every click including the
  third, which then opens the viewer. Coming back (browser Back restores the
  page) resets the screws. The 3D viewer has a "‹ Panel demo" link.
- e2e can run in Safari's engine: WALLVOL_E2E_BROWSER=webkit (35/35).
- Workflow (Parker): build on a branch, show him in the demo, then review
  (security, bugs), then merge.

### 00:40 · Knob always turns; help copy; screw easter egg

- Parker still didn't see the knob turn: turn() updated the angle only after
  its early returns, so on the SET UP screen (his panel was factory fresh), in
  menus, on the code pad and while locked the knob never moved. spinKnob()
  now runs first for every detent (a real knob turns whatever the screen
  shows). e2e checks it on the setup screen.
- "How to use the panel" rewritten as grouped bullets (Knob and screen,
  Menu, Sauna, Lock, Setup) and brought up to date (it still said "device
  menu" and "goes dark").
- Easter egg, unannounced (no cursor, tooltip or README mention): click a
  plate screw and it turns 60° counterclockwise; the third click spins it
  out and opens the 3D parts viewer (/hardware/viewer.html).
- e2e ports from WALLVOL_E2E_PORT / WALLVOL_E2E_MATTER_PORT (defaults 8099 /
  5599), since the reviewer's runs and mine collided on the fixed ports.

### 00:20 · Desktop: hover to turn the knob; setup list spacing

- Parker: turning the knob on a desktop should work by moving the mouse over
  it, no click. Rest the pointer on the knob (250 ms), then right / left =
  up / down, 8 px per detent; a quick pass over it does nothing (the demo
  drives real devices). Drag-in-a-circle and the wheel still work. e2e checks
  it (34).
- Setup: the "Demo devices (simulated)" heading overlapped its card (its
  negative margin relies on the page's flex gap, which didn't apply inside the
  demo block), and with no bottom button the last card ran into the phone's
  rounded corner. Both fixed.
- Review (airplay-tam-security-02) found two hover bugs, both fixed: a slow
  steady pass turned the knob (arming counted time since entering, not
  stillness; now 250 ms with under 3 px of movement), and after a press-drag
  the first nudge added the whole drag distance (hover now re-arms on press,
  release and while a button is down). e2e covers both.
- Parker: "the knob doesn't look like it's turning". Since the first version
  only the knurl rotated: its pattern repeats every 4° and a detent is 12°, so
  every step looked identical. The spun face now turns with it, with a short
  ease.
- Then Parker: drop hover-to-turn ("don't make it scroll without clicking").
  Removed; drag in a circle and the wheel remain. The face rotation and the
  setup spacing fix stay.

### 23:50 · Security hardening of the demo server (branch security-hardening)

The other session's security review (now "airplay-tam-security", the
reviewer; this session codes) found the API open to any website (blind
text/plain POSTs: start the sauna, start-over), DNS rebinding, LAN access with
`--lan`, the same on the Matter bridge, and a panel-page XSS through device
error text. Fixed: Host allowlist, JSON + matching Origin for changes, a
per-launch token (injected into pages for this computer, carried by the setup
QR link for the phone), a per-launch secret + Host check on the bridge, error
text cleaned on the server and rendered as text. e2e 33 checks (Security
section) + tests/test_security.py. Worked in a worktree; awaiting the
reviewer before merging.

### 23:45 · SECURITY.md: the retired Matter keys

Added SECURITY.md so anyone reading the history (or a secret scanner's alert)
knows the Matter controller identity in `a9629c8`..`7ad97a3` is retired: it was
replaced in `f73f2c3` before any device was paired, so nothing trusts it.
Decided not to rewrite history. The key is stored as hex inside matter.js
JSON, not PEM, so GitHub's built-in scanning is unlikely to match it.
Third-party scanners might; close any alert as revoked.

### 23:30 · Repo-wide doc review

Docs still described the first version (one speaker per panel, a Devices
menu on triple-push, a screen that goes dark, sauna mute = off). Updated:
AGENTS.md, CONTRIBUTING.md (drivers beyond speakers, `audio` / `startable`,
"local first" since HUUM and Traeger are cloud-only), STATUS (product, demo
features, next steps, test counts), PRODUCT_PLAN (whole-house panel, MENU and
Settings, sauna, Syng found, decided unlock), UX (menus, rules, setup demo
devices and rename, household / panel settings), APPLE (rows 1-3 done),
FINDINGS (new HUUM section), firmware/README (what the chip has vs the
demo), hardware/PARTS (optional NFC stickers), the watch README (on hold,
known HUUM gaps), pyproject and module docstrings. README by the main session.

### 23:10 · Settings → Name; + Add sauna off; help wanted

- "+ Add sauna" is commented out of the name-tap list until HUUM's multi-sauna API is known.
- Settings → Name opens a rename screen on the iPhone (`/setup?mode=rename`);
  the panel stays on SETTINGS and shows the new name.
- README: "Help wanted: two HUUM saunas" (what we'd need from someone with
  two saunas or a capture of the HUUM app's traffic).

### 22:45 · Live tuning with Parker: layout, menus, timer reset

- **Timer reset (real sauna):** each knob detent sent HUUM a bare `start`,
  which begins a new 3 h session, so the panel's and the HUUM app's timers
  restarted. The driver now sends the running session's startDate / endDate
  with a target change (test_huum covers both cases). The probe to confirm on
  the real sauna was blocked by the safety classifier; after restarting the
  demo server the session end stayed put. To confirm in the HUUM app.
- **Layout:** first attempt (centered number, bar moved to the edge) was wrong;
  Parker: keep the bar, move the number to the bar's middle, ring + time as one
  unit centered below. Done; Parker: "placement is much better".
- **Hold:** the start/stop ring waits 1 s before filling so triple clicks
  aren't eaten; holding the knob on a sauna = the same start/stop, no red ring.
- **Menus:** Parker got stuck in SETTINGS (no way out). Now: every list ends
  with ‹ Back / Exit; 2 clicks = back (iPod MENU), 3 clicks = top MENU from
  anywhere; pages from SETTINGS return to SETTINGS on every exit; lists scroll
  by swipe. Bug found: pickMenu cleared the return-to-Settings marker before
  the °F/°C choice used it. Also: the poll's re-render replaced menu items
  under a finger and swallowed taps; the list is only rebuilt when it changes.
- **Auto Update** setting (per panel, sim OTA log). **Dim Brightness** 0-100 %.
- **+ Add sauna** opens the phone straight on the HUUM sign-in.
- e2e: 30 checks, all passing. (Its wake tap had to move to a corner: the
  centered number counted it as half a double-tap.)

### 21:30 · Sauna timer ring, °F / °C, Settings and brightness

Parker's asks, all built in the demo and covered by the e2e test (28 checks):
- **Sauna start / stop** by long press (1.5 s) on the screen, like the HUUM
  app; the knob only sets the target while it's off. Parker then asked for "a
  round timer... a full circle that is getting more empty, with the numbers
  below": the bottom control is now that ring (⏻ when off + HOLD TO START;
  steam icon + orange ring + "2:56:44" while heating). HUUM gives startDate /
  endDate; the sim sauna runs 3 h sessions. Works with a real HUUM sauna.
- Bug on the way: the display's `power` modifier class matched the button's
  own `.power { display: none }` rule and hid the whole screen. Renamed to
  `startable`.
- **°F / °C**: double-tap the temperature; home-wide (`POST /api/units`).
- **Tap the name**: every device of that kind (SAUNAS) + "+ Add sauna".
- **Rename**: `POST /api/devices/{id}/rename`; example rename to "Backyard
  Sauna". Setup's name field hints "e.g. Backyard Sauna".
- **Triple-click = MENU** (Devices, Settings). Settings: Brightness, Dim
  Brightness, Temperature, Lock panel. Brightness is per panel
  (`POST /api/panels/{pid}/screen`). The sleeping screen now **dims to 5 %**
  (Parker) instead of going black.
- Flaky e2e "ENTER CODE" check: a poll sent before the lock POST landed
  briefly unlocked the page. The panel now ignores the server's lock state for
  2.5 s after a local change.
- HUUM name / sauna list: no endpoint found (see STATUS). Next: capture the
  new HUUM app's traffic.

### 19:15 · First real device: HUUM sauna

- Signed in with a HUUM account. Sign-in worked; the panel then
  showed "TypeError: unsupported operand type(s) for -: 'str' and 'int'".
- Real status reply: {"statusCode": 231, "door": true, "temperature": "90",
  "targetTemperature": "90", ...}: temperatures are strings. Python and C
  drivers now parse string-or-number. tests/test_huum.py uses that captured
  reply (target 194 °F, NOW 194°, DOOR OPEN, not heating).
- After the fix the panel shows a real HUUM sauna live: connected, 194 °F
  target (90 °C), NOW 192 °F.
- The offline label said "NO SPEAKER" for any device; now "OFFLINE".
- Firmware builds; e2e 18/18.
- Open: °C vs °F on the panel (the HUUM app is in °C); changing the target
  and stopping from the panel not yet tried on the real sauna.

### 19:05 · Demo-as-firmware-emulator: agreed direction, deferred

- Parker asked whether the demo should be the firmware running in an
  emulator. Advice given: yes, it's the standard embedded-UI practice (one
  codebase split into HAL + app/UI, with a desktop/browser simulator built
  from the same code; LVGL, TouchGFX, Qt for MCUs, Embedded Wizard, Slint all
  ship one; design mockups like Figma stay throwaway). For us: a C core
  (panel logic + LVGL) with ESP32 and WebAssembly builds; plate, knob and
  phone stay HTML; the server stands in for the network.
- Decision: not yet. Parker is adding features fast, so the HTML demo stays
  the place to try them; the firmware gets a running to-do list (STATUS)
  instead of per-change ports, and the restructure happens when things
  settle. Emscripten installed for later.

### 18:55 · Master Volume

- Parker: with more than one speaker, the Devices menu gets a "Master
  Volume" entry; on a knob it controls all speakers like the iPhone's
  volume. No groups.
- Server: MasterLink/MasterDriver (virtual device "master"): reports the
  loudest speaker's level (as iOS), sets every connected speaker to
  level × its ratio to the loudest (ratios remembered through 0, unknown
  levels follow the master), all at once. Appears in /api/panels devices
  right after the speakers when the home has 2+ audio devices; selectable
  per knob. Drivers gained `audio = True` (Sonos, HomePod, Syng, demo
  speakers). Two demo speakers added (Kitchen, Patio).
- e2e: 18/18 pass, incl. Master Volume in the menu, loudest level shown,
  40/20 → 50/25 after +10.
- Parker: keep the firmware in step with every demo change. Honest status:
  the chip is behind (no Devices menu, Master Volume, code keypad,
  readings, multi-device knobs). AGENTS.md now requires parity per change;
  catching up next.

### 18:45 · "HUUM sauna" did nothing: sign-in code had been deleted; e2e test

- Parker: clicking HUUM sauna did nothing. Cause: the list redesign
  (112e7dd) replaced a slice of setup.html that also held the HUUM/Traeger
  sign-in screens (ACCOUNTS, account(), accountFinish()); the rows called a
  function that no longer existed. Restored from 112e7dd^.
- Lesson: I was checking with screenshots and API calls, which can't catch a
  dead button. Added **tests/e2e_test.py** (Playwright, real clicks, own
  server on :8099 with throwaway settings): 15 checks covering setup and all
  add options, wrong HUUM/Traeger logins showing their errors, Matter code
  validation, a demo device end to end, knob, SET/CONFIRM CODE, wrong/right
  code, NFC unlock, factory reset, and no JS errors. All 15 pass. AGENTS.md
  now says to run it after UI changes.

### 18:35 · Demo devices could be mistaken for real ones

- Picked "Sauna" in setup expecting a real HUUM sauna (89 °C, heating to
  90 °C in the HUUM app) and got the simulated one
  (110°, NOW 70°): "I didn't log in on the demo".
- Simulated devices are now named "... (demo)" and hidden behind a "Show
  demo devices" row in setup. The real sauna/grill only appear after signing
  in under "Add by code or account" (HUUM has no local discovery).

### 18:30 · Unlock code is set on the panel, not the iPhone; "device" wording

- Parker: the code is a knob + panel thing. Removed the code field from the
  iPhone setup. The first knob hold now shows SET CODE then CONFIRM CODE on
  the panel's screen (knob turn/push or touch); mismatch → DIDN'T MATCH and
  start over; EXIT cancels without locking; on success the code is saved
  (salted hash, POST /set-code, refused while locked) and the panel locks.
- Setup said "Choose a speaker / Looking for speakers" while scanning; now
  "devices" everywhere it means any device.

### 18:20 · Real iPhone size; reset clears the page; HUUM host fix

- HUUM probe with a wrong login found the API host problem: sauna.huum.eu
  answers with an empty 200, api.huum.eu with a proper 403. Driver (Python
  and C) moved to api.huum.eu, empty replies = rejected login. Traeger's
  Cognito client id and API checked valid the same way. Real-account tests
  of HUUM / Traeger / Matter still need Parker in setup.
- Reset: the page kept each knob's old device in the status lines; a reset
  or start-over now clears all knob state, menus, code entry, last command.
- Phone frame: an iPhone 16 Pro (71.5 x 149.6 mm, 402 x 874 pt, Dynamic
  Island) at the panel's px-per-mm, so both scale together; the setup page
  renders at 402 pt and is scaled down. The Wi-Fi step's row was broken by
  the list redesign (now a proper row with an icon). `?phone=setup` opens
  the phone on load.

### 18:10 · Setup device list redesigned

- Parker: "this UI needs work, and it needs to work." The device list's
  cards were being squashed by the flex layout (rows clipped, no way to
  scroll to the rest) and mixed real and demo devices with long wrapped
  lines.
- Now: sections (In your home / On your network / Add by code or account /
  Demo devices), a coloured icon per device type, one truncating subtitle,
  badges (Set up, Password) and chevrons; rows are a 3-column grid so long
  text truncates; the page scrolls instead of squashing. The intro
  paragraph is gone ("For knob 1").
- Checked with headless Chrome renders (note: headless won't go narrower
  than ~500 px, which first looked like clipping).
- Parker is already an Apple developer with wip.computer: APPLE.md and
  STATUS updated.

### 18:00 · Unlock code; firmware HUUM + lock; what we need from Apple

- Parker's lock spec: **hold to lock; unlock with a 4-digit code or an
  iPhone tap.** The hold no longer unlocks.
- Setup (new panels) asks for the code; the panel keeps a salted SHA-256.
  POST /unlock-code: 5 wrong tries → 30 s lockout. Locked panel: touch, turn
  or push opens ENTER CODE (dots + keypad 1-9 / DEL / 0 / EXIT; knob turns
  move the highlight, push presses; taps and typing work too; closes after
  10 s idle). Tested via the API: wrong ×5 → locked out (even the right code
  refused), after 30 s the right code unlocks. Keypad not clicked through in
  a browser yet.
- Firmware: HUUM driver in C (HTTPS, cert bundle, door check), lock state in
  NVS, signed iPhone unlock endpoint (mbedtls HMAC, SNTP, nonce ring). Builds;
  76 % of the OTA slot free. The code keypad on the chip is next.
- Parker asked about sharing saved passwords and what's needed from Apple:
  docs/APPLE.md (Developer Program $99/yr, a domain for the App
  Clip/NFC links; MFi and Matter certification optional; Password AutoFill
  for HUUM/Traeger logins with Face ID, sent to the panel over the encrypted
  setup connection; an app can't read the Keychain on its own).

### 17:45 · NFC unlock with an iPhone (demo, end to end)

- Each panel gets a secret unlock key at setup, handed to the iPhone in the
  setup response (Bluetooth in the product); the demo phone keeps it in
  browser storage, standing in for the Keychain. Factory reset forgets it.
- The lock moved from the web page into the panel (server): POST /lock from
  the knob hold, `locked` in /api/panels.
- POST /unlock checks HMAC-SHA256(key, "panel|ts|nonce"): timestamp within
  60 s, nonce never seen, constant-time compare. The tag itself only holds a
  URL, so copying it, or replaying a message, does nothing.
- Panel: locked screen says HOLD KNOB / OR TAP IPHONE; a "Tap iPhone (NFC)"
  button opens /unlock in the phone frame: "Unlock with Face ID" (simulated),
  signs with WebCrypto, and the panel unlocks.
- Tested through the API with real signatures: wrong key refused, 5-minute
  old message refused, fresh one unlocked, replay refused. The browser
  WebCrypto path hasn't been clicked through yet.
- Firmware and real iOS app sides are still to do (STATUS).

### 17:30 · Traeger grill, live readings; Matter keys leak fixed

- Order from Parker for the wall panel: sauna, lights, Traeger. Watch app
  on hold.
- **Leak fixed:** with the repo as the settings folder, the Matter bridge's
  fabric (root key pair, NOCs) lived in `./matter/` and an earlier
  `git add -A` committed it. Untracked + gitignored, fabric deleted and
  regenerated. No device had been commissioned and nothing was pushed, so
  the key in history controls nothing.
- `wallvol/drivers/traeger.py`: Traeger cloud as documented by the community
  HA integrations: Cognito sign-in, `/users/self` for grills, pre-signed MQTT
  over WebSocket (paho-mqtt) for status on `prod/thing/update/<thing>`,
  `/things/<thing>/commands` ("90" refresh, "11,<°F>" set). **Safety:** only
  changes the set temperature while the grill is cooking (system_status 4-8),
  never ignites or shuts down; level 0 ignored; 5 °F steps.
- Live readings: drivers may implement `get_reading()`; the screen shows
  "NOW 165°" (and "PROBE 140°", "DOOR OPEN", "OFFLINE") under the target.
  HUUM shows the sauna's temperature and door; Traeger the grill and probe;
  the simulated sauna and grill heat ~1°/s so the demo shows it.
- Setup: "Connect a Traeger grill" (same sign-in step as HUUM).
- Tested: simulated sauna through the API (reading climbed 70 → 76 °F over
  6 s at a 95% target). Not yet tested with the real grill or sauna.

### 17:15 · Apple Watch sauna app; NFC unlock idea

- `apps/watch-sauna/`: a watch-only SwiftUI app (XcodeGen project, watchOS
  10+). Digital Crown = target temperature, current temperature in red while
  heating, Start/Stop, door-open warning and the same start refusal as the
  HUUM app; HUUM cloud directly with the login in the Keychain; a demo sauna
  (`-demo`, `-heat`). Builds with xcodebuild and runs in the watchOS 26.2
  simulator (screenshot in docs/images/watch-sauna.png). The Matter bridge
  now exits with its server (it was surviving restarts and blocking the next
  one).
- Parker asked whether an iPhone could be required to unlock a locked panel
  via NFC. Answer and plan: a passive NFC tag behind the glass opens the app;
  Face ID; an unlock signed with a key from setup. The panel can't read the
  iPhone (Apple restricts card emulation to Wallet keys). Recorded in
  PRODUCT_PLAN, UX and STATUS; not built yet.

### 17:05 · HUUM sauna

- `wallvol/drivers/huum.py`: HUUM's cloud API (the one the HUUM app and Home
  Assistant use): Basic auth to sauna.huum.eu, status / start / stop,
  °C 40-110 shown as a °F target (104-230). Level 0 stops it. Refuses to
  start with the door open, like the HUUM app. Written directly on aiohttp
  (three calls) rather than adding the `huum` library.
- Setup: "Connect a HUUM sauna" asks for the HUUM app login in the setup
  page (never in chat), checks it once, and stores it only in the local
  settings. Generic `/setup/account` endpoint, ready for Traeger.
- Not yet tested with the real sauna.

### 16:55 · Matter lights (real devices)

- Outdoor Matter plugs/dimmers targeted: **Tapo P400M** (outdoor plug, two outlets) and
  **Tapo P430M** (outdoor dimmer plug), both Wi-Fi Matter.
- `wallvol/matter/bridge.mjs`: a local Matter controller on matter.js
  0.17.9 (Node), started by the server on 127.0.0.1:5541, storing its fabric
  in the settings folder. Commission with a Home app pairing code
  (multi-admin: Apple Home keeps the device), read and set on/off and level.
- `wallvol/drivers/matter.py`: matter-switch (ON/OFF) and matter-dimmer (%)
  through the bridge. Each endpoint is its own device, so the P400M becomes
  "Outside Light 1" and "2".
- Setup: "Add a Matter device" (pairing code + name), adds every endpoint
  to the home and syncs other panels. run.sh installs the bridge.
- Not yet tested with real plugs: needs a Home app pairing code.

### 16:45 · 3D parts and viewer

- `hardware/cad/model.py` (CadQuery) builds the wall mockup to real Decora
  standards: printed strap, screen face (window + acrylic recess), knob face,
  board housing, encoder bracket and acrylic cover, plus stand-ins for the
  board, encoder, knob, plate and box. Board and box sizes are APPROX until
  measured.
- Outputs committed: STL per part for 1/2/3-knob panels, printables as STL +
  STEP, the acrylic as DXF, and `parts.json`, which the viewer reads.
- `hardware/viewer.html` (three.js): rotate, explode slider, show/hide parts,
  print/buy tags, 1-3 knobs. Served by the demo at /hardware/viewer.html.
- Demo buttons now only appear when they'd do something.

### 16:15 – now · ESP32 firmware begins

- **Hardware chosen for the prototype** (Parker: "you tell me what the best
  parts are, and dev for that"): **Waveshare ESP32-S3-Touch-LCD-1.9**, the same
  1.9" 170×320 screen size as the product spec, with capacitive touch (CST816),
  ESP32-S3R8, 16 MB flash, 8 MB PSRAM and USB-C, plus **EC11-type push
  encoders** (Bourns PEC11R-4220F-S0024). An M5Stack Dial was the faster
  alternative but has a round screen.
- **Framework: ESP-IDF v5.5.5** (installed at ~/esp/esp-idf), not Arduino,
  because the product needs OTA updates, BLE provisioning, TLS and the HomePod
  crypto. v5.5 over v6 for component maturity. Graphics with LVGL 9.
- **Pins are settings, not guesses.** Waveshare's docs don't publish this
  board's GPIO map (the only table found is for their separate screen module),
  so every pin is in `idf.py menuconfig` with defaults marked VERIFY.
- Written so far: partition table with two OTA slots, sdkconfig defaults, the
  C driver interface mirroring the Python one, Sonos (SOAP/HTTP) and Syng
  (JSON-RPC/wss) drivers, board bring-up (ST7789 + CST816 + LVGL + backlight),
  encoders (interrupt quadrature decoding, push switch), Wi-Fi.
- Then the panel state machine (a port of the web prototype: click counting,
  hold-to-lock with the 3 s delay, idle, mute, the touch level bar, a screen
  that follows the focused knob), the LVGL screen, a network task per knob
  (newest-level sends, 1.5 s polling, reconnects) and `main.c`.
- **First build passes** (16:40). Fixes on the way: esp_lvgl_port now needs
  LVGL 9.3 (`LV_COLOR_FORMAT_RGB565_SWAPPED`), and three buffers the compiler
  proved could truncate. App image 1.3 MB, 78% of each OTA slot free.
  firmware/README.md covers build, menuconfig, flash and wiring.
- Next: hardware bring-up when the board arrives (verify pins, display
  offset, touch, encoder direction); then the Devices menu, BLE setup and
  HomePod (pairing, encryption, MRP, Digest auth on the chip).
- Process: Parker asked for commits as we go, robust commit messages, and this
  dev log. AGENTS.md now requires both.

### 16:15 · Parts lists

- **hardware/PARTS.md:** desk prototype (~$35 for one knob), wall mockup
  (3D-printed Decora strap and faces, laser-cut black acrylic, any Decora
  plate, an old-work box, USB-C power) and product reference (two-module PCB,
  certified ESP32-S3 module, certified AC-DC module needing UL/ETL, a
  rechargeable cell for the desktop version, since a 9 V battery would drain in
  hours).
- **hardware/BUY.md:** by store: Waveshare, Amazon, Mouser, DigiKey, Micro
  Center, Adafruit, SendCutSend/Ponoko. Exact MPN for the encoder; store
  searches elsewhere, since listings change.
- **3D parts:** Homebrew's OpenSCAD cask is disabled (fails Gatekeeper), so the
  models will be **CadQuery** (Python) → STL for printing and STEP for
  Fusion/Onshape/SolidWorks, plus a rotatable, explodable web viewer. CadQuery
  is installed in `.venv-cad/`. In progress.

### 15:55 – 16:12 · Multi-knob panels and device kinds

- **Up to three knobs, one screen** (2-, 3- and 4-gang plates drawn at real
  Decora widths: 114.3 / 160.3 / 206.4 mm, gangs 46.04 mm apart). Each knob
  controls its own device; the screen follows the knob being touched and says
  KNOB 1/2/3; clicking a knob on a setup code sets up that knob.
- **Not just speakers** (Parker: "sauna, outside light 1, outside light 2,
  speaker 1"). Drivers declare a kind: **level** (%), **temperature** (a °F
  target across a range) or **switch** (ON/OFF). Simulated sauna, grill,
  outside lights and dimmer are in setup so the demo can show a whole-house
  panel.
- **Real device targets:** a HUUM sauna, a Traeger grill and Matter plugs/dimmers for
  outdoor lights.
  Plan: Matter plugs first (local; needs a Home app pairing code), then HUUM
  (cloud account) and Traeger (cloud account, read-mostly at first for safety).
- README: one-knob "switch devices" image strip and a three-knob image, all
  rendered from the prototype's CSS by `tools/render_images.py`.
- Instructions and the ESP32 log moved into show/hide sections.

### 15:29 – 15:56 · One panel, whole house; demo polish

- Screen fills the **whole Decora opening** (black glass, no insert frame).
  Hardware note: either a ~2.9" bar display, or black glass over a smaller one
  (how premium smart switches do it).
- Model changed twice in quick succession, as Parker refined it:
  1. one panel = one speaker, with **+ Add panel** (15:40), then
  2. **one panel controls everything**: triple-click the knob for a Devices
     menu (switch, or + Add device), panels in a home **sync** their device
     lists while each keeps its own default, and the **AirPlay password is
     asked once per home** (15:48).
- **docs/UX.md:** a tree of every control, screen state and setup step, with a
  state diagram.
- README images now rendered from the prototype; doing so caught two real
  bugs: the OFFLINE screen was blank (CSS class clash) and the menu's active
  dot wrapped.
- Demo size: 1.75× by default, − / + controls, and a credit-card outline for
  true physical size (CSS pixels differ by display). Safari was caching the old
  page, so pages are now served `no-store`.

### 14:44 – 14:59 · Web prototype becomes an installable demo

- **wallvol** package: Sonos, HomePod and Syng drivers behind one interface,
  a server that plays the ESP32's role, speaker discovery, and a browser panel
  drawn from the Model 01 mockups.
- Interaction decided by Parker while using it: push the knob or touch the
  screen to **wake**; **double-push** (or tap the mute circle) to mute;
  **hold** to lock (the red ring waits 3 s, then fills for 3 s); the volume bar
  is **touch-sensitive**.
- **Out-of-box setup simulated:** factory reset → SET UP code → a phone flow
  standing in for the App Clip (Wi-Fi simulated, real network scan, real
  HomePod pairing) → panel live. An ESP32-style chip log narrates it, with
  simulated steps marked (sim). Factory reset made a true wipe ("act as if I'm
  a brand new user").
- `pip install`-able with a `wallvol` command; `--lan` lets a real iPhone scan
  the setup code. README, AGENTS.md ("tell Claude to run this") and
  CONTRIBUTING.md (add a driver) written for an open-source release.
- The setup page is a web page, not an iOS app: Safari on iPhone has no Web
  Bluetooth, so the real version must be native (AccessorySetupKit + App Clip).

### 14:05 – 14:31 · Syng: from impossible to one JSON message

The requirement Parker set: control must work **no matter who starts the
music**.

1. **Through a HomePod** (14:05): when music is started on a HomePod (Siri),
   that HomePod leads the AirPlay group and its remote-control channel can set
   any member's volume, including the Syng pair. Confirmed by ear. But when the
   iPhone leads (normal AirPlay), the HomePod can't see the group, and a relay
   attempt failed. Not good enough on its own.
2. **Network survey:** the Cells advertise `_syng._tcp` (role primary /
   secondary, shared room ID, which is how a pair is identified). Open ports:
   SSH, rpcbind, Spotify Connect, TIDAL Connect (2019), AirPlay, and **8765**.
3. **Packet capture** of the Syng iPhone app via USB (`rvictl` + `tcpdump`):
   the app talks to the primary Cell on 8765, but the traffic is TLS.
4. **No Android app exists** (Syng lists it as TBD), so APK analysis was out.
5. **The iPhone app runs on Apple Silicon Macs.** Its binary is encrypted, but
   it writes a debug log to its container. Moving its slider logged the exact
   call: `source_set_volume` with `source_id: "airplay2"`, volume 0-1.
6. Sent it from the Mac: the Cells dropped and came back, confirmed by ear,
   and the Den slider in Apple Music's AirPlay pop-up followed. No login.

### 13:50 – 13:53 · Docs and the group test

- Product plan and engineering handoff from the Claude Desktop planning chat
  added to `docs/`; the product is the **two-gang Decora** knob + screen (the
  earlier touch-LED-bar idea is superseded).
- **Group test passed:** with three speakers AirPlaying from the iPhone, one HomePod
  was halved and the other two didn't move.

### 13:05 – 13:40 · Proof on real speakers, then the repo

Before the repo existed, from the Mac on the home network:

- **Sonos Play:5:** volume read and set with SoCo while it played an AirPlay
  stream. No setup at all. Confirmed by ear, and the iPhone's slider followed.
- **HomePod:** blocked at first. Speaker & TV Access had to be "Anyone on
  the Same Network". With the AirPlay password off, pyatv worked. With it on,
  stock pyatv failed in every combination (four different passwords gave the
  same 470), which turned out to be the pairing mode, not the password.
- **Research** pointed at persistent pairing with the password as the PIN
  (lead from the airplaydroid project). A one-off script paired, then
  **falsely reported success**: pyatv was answering volume from its own local
  state and nothing reached the speaker. Parker caught it ("I didn't see or
  hear it"). Lesson recorded: confirm by ear.
- The real fix: force pyatv's remote-control tunnel, then answer the HomePod's
  **Digest** challenge (user "AirPlay") on the tunnel's RTSP SETUP, keeping the
  same CSeq. Confirmed by ear with the password on.
- **13:39:** repo initialised (MIT, README, FINDINGS, the scripts), now in
  `spike/`.

### Before 13:00 · The idea (Claude Desktop chat)

- Problem: with music on several HomePods, a HomePod's own buttons change the
  whole group; the only per-room control is the iPhone's AirPlay sliders.
- Product: a wall control per room, no hub, keep AirPlaying from the phone,
  an iOS app for setup only, OTA updates from day one, per-brand drivers.
- Design canvas and product plan made there (now in `docs/`).

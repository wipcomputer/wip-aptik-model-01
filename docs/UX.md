# UI and UX map

Everything a person can see or do with the panel and its setup, as a tree. This
is the behaviour spec: the web prototype (`wallvol/web/`) implements it today,
and the ESP32 firmware and iOS app should follow it.

![Aptik Model 1 front view](images/panel-front.png)

![One knob switching devices](images/one-knob-switching.png)

![Three knobs and one screen](images/panel-three-knobs.png)

## 1. The panel (Aptik Model 1)

```
Panel (2-, 3- or 4-gang Decora: 1 to 3 knobs plus one screen, screen on the right)
├── Each knob gang: knob (endless encoder with push switch), controlling its own device
│   ├── Touch / turn / push .......... puts this knob in focus: the screen shows its device
│   │                                  ("KNOB n" under the name, when there are several)
│   ├── Push on a setup / Add Device code .. the code switches to this knob
│   ├── Knob with no device ...... its screen shows "Add Device", KNOB n and its own setup code until
│   │                                a device is added; a push doesn't pick one; tap the code to set it up
│   │                                  (pushing the knob already shown on Add Device cancels;
│   │                                  three pushes open its MENU)
│   ├── Turn ......................... level up/down, 2% per detent (a temperature: its range)
│   │                                  (in a menu: move the highlight; on BRIGHTNESS: 5% steps)
│   ├── Push once .................... wake the screen
│   │                                  (in a menu: pick the highlighted item)
│   │                                  (on the Add Device code: cancel)
│   ├── Push twice (within 350 ms) ... mute / unmute (level remembered)
│   ├── Push three times ............. the top MENU, from anywhere (menus, settings, a level
│   │                                  being set): Devices (this knob's device list) and Settings
│   │                                  (Brightness, Dim Brightness, Temperature °F/°C, Name,
│   │                                  Auto Update, Lock panel)
│   ├── In a menu or setting: push once = pick / save · push twice = back one level (like the
│   │                                  iPod's MENU button; from MENU: the main screen) · three = MENU.
│   │                                  A single push waits the 350 ms click gap to be sure it's alone.
│   │                                  Every list ends with ‹ BACK (one level up; from the top, the main screen).
│   │                                  Pages opened from SETTINGS always return to SETTINGS
│   │                                  (save, pick, idle, ‹ BACK on the code pad).
│   ├── Hold, on a sauna ............. same as holding the timer ring: start / stop (no red
│   │                                  lock ring; lock from Settings → Lock panel)
│   └── Hold ......................... after 3 s a red ring starts filling;
│                                      when full (~6 s) the whole panel locks
│                                      (first lock: SET CODE then CONFIRM CODE on the panel;
│                                       locked: touch / turn / push opens ENTER CODE)
│                                      (release early: nothing happens)
└── Screen gang: screen (black glass filling the whole Decora opening, touch)
    ├── Touch anywhere ............... wake the screen
    ├── Tap or slide the volume bar .. set the focused knob's level directly (2% steps)
    ├── Tap the mute circle .......... mute / unmute the focused knob's device
    ├── Tap the device's name ........ KNOB TARGET: every device of that kind, then CHANGE NAMES
    │                                  (+ ADD SAUNA is commented out for now: one sauna, and HUUM's
    │                                  multi-sauna API isn't known; see README → Help wanted)
    ├── Double-tap a temperature ..... UNITS screen: °F / °C for the whole home (tap, or turn + push)
    ├── Sauna: hold the timer ring ... nothing for 1 s (so quick clicks stay clicks), then a white
    │                                  ring fills for 1.5 s and the sauna starts or stops;
    │                                  a short tap does nothing
    ├── Swipe a menu list ............ scroll it (the knob keeps the highlight in view)
    ├── Tap a menu item .............. pick it
    └── Tap a setup code ............. open the phone setup (prototype: the phone frame)
```

How each kind of device is shown and stepped (the driver says which):

```
Device kinds
├── level ........ speakers, dimmers: 0-100 %, 2% per detent, mute remembers the level
├── temperature .. sauna, grill: a target across the device's range, in °F or °C (home setting)
│                  (e.g. sauna 110-195 °F, grill 165-500 °F); grill: mute = off, level remembered
│                  sauna ("startable"): the knob only sets the target while it's off; long press
│                  on the timer ring starts / stops it; double push and mute do nothing
└── switch ....... plugs, lights: ON / OFF; turn right = on, left = off;
                   double push or mute circle toggles; no bar or mute circle shown
```

**Unlock with an iPhone** (built in the demo): tap the iPhone on a locked
panel's glass (an NFC tag behind it opens the app), Face ID, and the app sends
an unlock signed with the key the panel gave it at setup. Only iPhones that set
the panel up (or added a device to it) can unlock it.

Rules that apply everywhere:

- A touch on dimmed glass only wakes the screen. It never changes anything.
- A locked panel ignores turns, taps and mute. It unlocks with its 4-digit code
  (ENTER CODE, by knob or touch) or a paired iPhone, not with a hold.
- Turning the knob or setting a level unmutes.
- The screen dims after 6 s without input, to the Dim Brightness level (30 % by
  default, Settings → Dim Brightness; 0 % = dark). Setup codes stay lit.
  Touching the screen, or moving the cursor onto it, wakes it.
- Volume changes made elsewhere (the phone's AirPlay slider, the speaker's own
  buttons) show up on the panel within about 1.5 s. Syng is the exception
  for now: its volume can't be read yet.

## 2. Screen states

![Every screen state](images/screen-states.png)

```
Screen
├── 01 IDLE ........ dimmed to Dim Brightness (30 % by default)
├── 02 VOLUME ...... where it is (its Location, capitals) with what it is under it (its model):
│                    "DEN" / "HOMEPOD MINI" · "KNOB n" (several knobs) · level, temperature or ON/OFF ·
│                    for a sauna/grill a live reading under it: "NOW 165°" · "PROBE 140°" ·
│                    vertical bar · mute circle (outline)
├── SAUNA OFF ...... target dimmed · "OFF · NOW 70°" · empty ring with ⏻ · "HOLD TO START"
├── SAUNA ON ....... target · "NOW 165°" · orange ring, full at the start, emptying as the
│                    session runs, steam icon · time left under it ("2:56:44")
│                    Layout: the bar stays where it is on every screen; the target sits at the
│                    bar's middle with its reading under it; ring + time are one unit centered
│                    in the space below the bar. Changing the target keeps the session (HUUM's
│                    start is sent with the running session's startDate / endDate).
├── 03 MUTED ....... number dimmed · bar empty · mute circle solid red
├── 04 LOCKED ...... number and bar dimmed · lock icon · "ENTER CODE" / "OR TAP IPHONE"
├── SET / CONFIRM CODE  first lock only: choose 4 digits on the panel, then again; mismatch →
│                    DIDN'T MATCH and start over; ‹ BACK cancels (stays unlocked)
├── (every list) .. no lines: the highlighted item is bright text on a white 5 % rectangle;
│                    sections are set apart by space
├── ENTER CODE ..... 4 dots · keypad 1-9, DEL, 0, ‹ BACK · turn = move highlight, push = press,
│                    or tap; wrong → WRONG CODE; 5 wrong → WAIT 30 S; closes after 10 s idle
├── 05 SETUP ....... "Hello." and "Scan with iPhone", changing language every ~7 s (every third
│                    English, each pulsing up as it arrives) · "KNOB n" (several knobs) · the setup
│                    code as light dots on black, centred · dims after 10 s untouched; the knob or
│                    the screen wakes it · on page load of a panel not set up (and after a factory reset) a boot: the
│                    WIP logo sprite cycles, then fades; a set-up panel loads lit, no boot · never dims
│                    while the phone is open
│   ├── ADD DEVICE . same screen, titled "Add Device" (from a Devices menu). On a knob that already
│   │                has a device, clicking (scanning) the code puts it away, and so does a new device
│   │                being installed; the knob keeps its default. An empty knob keeps its code.
│   └── CHANGE NAMES  same screen: "Change names", the location, the code, "Scan with iPhone"
│                    (from Change names / Settings → Name). The code is the iPhone's names page (a
│                    real link locally); clicking it stands in for the scan and opens the phone. A
│                    push, a turn or a minute puts it away; back to SETTINGS if it came from there
├── 06 DEVICES ..... "DEVICES" (or "KNOB n") · list of the home's devices; with 2+ speakers,
│                    MASTER VOLUME right after them (all speakers together, balance kept)
│                    (green dot = connected, red = offline, ● = active)
│                    · "+ ADD DEVICE" last
├── MENU ........... (triple push) DEVICES · SETTINGS · ‹ BACK
├── SETTINGS ....... BRIGHTNESS (awake, 10-100 %) · DIM BRIGHTNESS (asleep, 0-100 %, default 30 %)
│                    · TEMPERATURE (°F / °C) · NAME (shows the CHANGE NAMES code for the iPhone)
│                    · AUTO UPDATE (On: installs new firmware releases on
│                    its own; Off: only from the app) · LOCK PANEL · ‹ BACK
├── BRIGHTNESS ..... title · big "80%" · bar · "PUSH OR TAP TO SAVE"; turn = 5 % steps,
│                    or tap / slide the bar; previewed live; saved per panel; 6 s idle also saves
├── UNITS .......... °F · °C (● = current); home-wide
├── KNOB TARGET .... (tap the name or the line under it) every device of that kind; below them, in its own section
│                    (spaced down), CHANGE NAMES (the one shown; its code, typed on the iPhone), INSTALL DEVICE
│                    (its Add Device code: the phone's device list for this knob) · ‹ BACK
│                    ("+ ADD SAUNA" is off for now: one sauna)
└── OFFLINE ........ number and bar dimmed · "OFFLINE" in red
                     (active speaker unreachable; not in the original mockups)
```

How the panel moves between them:

```mermaid
stateDiagram-v2
    [*] --> SETUP: factory fresh
    SETUP --> VOLUME: phone setup finished
    IDLE --> VOLUME: touch / push / turn
    VOLUME --> IDLE: 6 s idle
    VOLUME --> MUTED: double push / tap circle
    MUTED --> VOLUME: double push / tap circle / turn / bar
    VOLUME --> LOCKED: hold ~6 s
    MUTED --> LOCKED: hold ~6 s
    LOCKED --> VOLUME: hold ~6 s
    VOLUME --> MENU: triple push
    MENU --> DEVICES: Devices
    MENU --> SETTINGS: Settings
    SETTINGS --> BRIGHTNESS: Brightness / Dim Brightness
    BRIGHTNESS --> VOLUME: push / tap / 6 s idle (saved)
    VOLUME --> UNITS: double-tap the temperature
    VOLUME --> KNOB_TARGET: tap the name
    DEVICES --> VOLUME: pick a speaker / 6 s idle
    DEVICES --> ADD_DEVICE: pick + Add device
    ADD_DEVICE --> VOLUME: phone finished adding / knob push cancels
    VOLUME --> OFFLINE: speaker unreachable
    OFFLINE --> VOLUME: reconnected
```

## 3. Phone setup (the App Clip; prototype: `/setup`)

```
Setup on iPhone
├── New panel (scan the setup code)
│   ├── 1. Set up your Aptik ......... opens straight here (its picture, "Step 1 of 3 · Wi-Fi"), no
│   │                                   intro screen: the panel joins this iPhone's network (simulated)
│   ├── 2. Your devices (the hub) .... ‹ Back to Wi-Fi (not when adding a device). Sections, each
│   │   │                               device in its place:
│   │   ├── {Panel} · Default Knob Target one per knob of every panel in the home (this panel first;
│   │   │                               "Default Knob 2 Target" when a panel has more than one knob): its
│   │   │                               default device, or "Drag a device here" by a tiny Aptik icon (that knob lit)
│   │   ├── Installed on Aptik ........ everything installed, on a knob or not; with 2+ speakers, a
│   │   │                               Master Volume row (all speakers together): drag it onto a knob
│   │   ├── On your network · not installed on Aptik ... a live scan (Sonos, HomePod, Syng) plus
│   │   │                               plugged-in demo devices ("HomePod · demo")
│   │   ├── Plug in the demo devices .. while any are unplugged · Scan again
│   │   ├── Add by code or account .... Matter (pairing code), HUUM, Traeger (sign in); local only
│   │   ├── tap a device .............. its names (3), then back here with "✓ Kitchen installed on
│   │   │                               Aptik": install every device on the network one after another
│   │   ├── hold and drag a device .... onto a knob's slot: it becomes that knob's default (installed:
│   │   │                               at once; not yet: through its names first)
│   │   ├── the first device picked ... goes on the knob whose code was scanned (setup code, Add
│   │   │                               Device code or + Add device); later ones only install. Tapping
│   │   │                               another knob's code moves an open phone to that knob in place
│   │   ├── panels added on the page .. show up while the list is open
│   │   └── Done ...................... closes the phone (a real phone: "All set")
│   └── 3. Names ...................... ‹ Back to the list; Panel Name (this panel; empty = "Wall Panel N"),
│       │                               Location Name (from the device: the location it has, else its
│       │                               name, e.g. Backyard; never from the panel's name), Device Name
│       │                               (its model, e.g. Traeger grill), as its Virtual Devices card;
│       │                               "Install on Aptik" (or Save) returns to the list
│       └── AirPlay password .......... only for a HomePod with a password and none saved
│           ├── first time: typed once, saved for the whole home
│           ├── later HomePods: "Uses your home's saved AirPlay password"
│           └── saved one rejected: asks again, saves the new one
└── Add a device (scan the ADD DEVICE code, or + Add device in a knob's menu)
    └── the same list, without Wi-Fi; the first device picked goes on that knob
└── Names (Settings → Names on the panel, or CHANGE NAMES in KNOB TARGET)
    └── Panel Name, Location Name, Device Name; Save keeps the screen and shows "✓ Saved"
        (it fades). Every panel's menus show the device name, and the screen's top line
        the location. Location is where the device is ("Den" for "Den Pod"); a
        device keeps its first name as its location until one is set
```

Errors shown in setup: no speakers found (scan again), wrong AirPlay password,
HomePod refusing pairing after earlier failures (with the wait time), Speaker &
TV Access not set to "Anyone on the Same Network", HomePod unreachable.

## 4. A home with several panels

```
Home
├── Household (synced to every panel)
│   ├── devices that have been set up (name, address, pairing key or login)
│   ├── the AirPlay password (asked once)
│   └── °F or °C
└── Each panel
    ├── its name (Panel Name on the phone, or a double-click on its pill; else "Wall Panel N")
    ├── its knobs (1-3), each with its own device (starts as the one it was set up with)
    ├── each knob's Devices menu lists every household device
    ├── its lock and 4-digit code, and the iPhones that can unlock it
    └── Brightness, Dim Brightness, Auto Update
```

- Adding a device on any panel adds it to every panel's menu. No knob's
  device changes because of another panel.
- Factory reset of one panel: it forgets its own settings and its name, and shows
  the setup code again. The household's devices stay.
- The main screen's two lines: where the device is (its Location, e.g. DEN), then
  what it is (its model, e.g. HOMEPOD MINI: a real HomePod reports it on the
  network; a demo device says what it stands in for). Its own name is on the phone
  and in Settings.

## 5. Prototype-only controls (the web page around the panel)

```
Web prototype (a landing page in wip.computer's style: its header, type, white background, footer)
├── Addresses ...................... /local the real thing on this network (/ goes there); /web/ the
│                                    web demo (the same pages in the browser, demo devices only), so
│                                    both can be compared from one server
├── Header ......................... wip.computer's logo sprite + WORK IN PROGRESS (frosted once
│                                    scrolled); "Open source on GitHub" on the right
├── Hero ........................... "Aptik, Model 1" (Georgia, the site's headline), "Local Demo" /
│                                    the tagline under it in italic: "The missing control knob." (web
│                                    demo; a typing rotation is in virtual.js but off, TAGLINE_TYPES, like
│                                    wip.computer's: "The missing control knob.", then typed in full
│                                    "...for your home.", then only the ending: "partner's iPhone.",
│                                    "iPhone.", then all erased and "The missing control knob." stays); the web demo adds
│                                    "Try the demo ↓" and "Use virtual panel with your real devices →"
│                                    right under that, then the copy (section 6)
├── QR hint ........................ while the panel waits for setup and the phone is closed: "Click the
│                                    QR code to simulate scanning it with your phone ↓" above the panel,
│                                    the arrow right over the code; fades up once "Make it yours"
│                                    (locally, the hero's text) passes under the header, away again
│                                    when it comes back down
├── Panel and phone ................ always on screen; the tabs below change the page, not the panel
├── Other panels ................... with 2+ panels the next one or two peek out behind the plate on the
│                                    right as rounded plates; hover brightens, click switches (a dip to
│                                    90% and back, and the screw slots turn 15° left and back)
├── Panel pills (under the panel) .. one per panel: its own name (where it's mounted: the Panel Name in setup
│                                    or Names) or "Wall Panel N", never what its knobs control | its knob
│                                    count ("1 Knob"); double-click edits only the name; the count follows
│                                    the + / − on the plate; + Add panel; − Remove {panel name} with 2+ panels; Reset {panel name}
│                                    once it's set up (factory reset: the setup code again)
├── Plate screws (easter egg) ...... click: the screw turns 60° counterclockwise (unscrewing);
│                                    the third click spins it out and opens the 3D parts viewer
├── Mouse on a knob ................ drag in a circle, or the scroll wheel
├── Phone frame .................... an iPhone 16 Pro at true scale (same px/mm as the panel); the page
│                                    inside renders at 402 pt and is scaled; opens from a setup code or
│                                    Tap iPhone; × closes it; ?phone=setup / ?phone=unlock opens it on load
├── Knob + / − .................... a faint circle on the bottom-right corner of the last knob's
│                                    insert; roll over it for + (add a knob) and − (remove that
│                                    one): 1 to 3 knobs, a 2-, 3- or 4-gang plate. Only + at 1,
│                                    only − at 3. Always shown on touch screens
├── Tape measure ................. a small, faint icon on the panel's left (under its left corner on a
│                                    phone); opens Size: − / + (5% steps), Reset; opens at 78% (100% =
│                                    1.75x the original); Actual size… shows a credit-card outline to
│                                    match. A click elsewhere or Esc closes it. About the screen, not the
│                                    panel, so it's tucked away rather than in Settings
├── Tabs, row 1: the demo, right under the hero's copy; the black bubble slides to the tab you
│   │                                pick (like apple.com's shop tabs) and each page fades in (every load opens on Virtual Aptik)
│   ├── Virtual Aptik .............. the panel itself: the QR hint, the panel and its phone, the
│   │                                panel pills. Opening the phone (setup, NFC) or a Factory reset
│   │                                comes back to this tab. In theater mode this row and its open tab
│   │                                stay lit; row 2 and the rest dim
│   ├── Virtual Devices ............ Den (HomePod), Kitchen (HomePod mini), Studio (Syng), Bedroom
│   │                                (Sonos), Sauna (HUUM), Backyard (Traeger grill), Outside Light (Matter
│   │                                plug), Kitchen Lights (Matter dimmer). A card each, with the phone's icon for it: Unplugged /
│   │                                "On the network · not set up" / its live state; "Plugged in" puts it
│   │                                on the network (setup finds it) or pulls it (OFFLINE until back);
│   │                                Plug them all in · Unplug all
│   ├── Real-time Log .............. the panel at a glance and its chip log
│   │   ├── Knobs .................. three cards side by side, always: dot + "Knob N" + connection, what
│   │   │                            it controls (name · model · in location), its last command; a knob
│   │   │                            the panel doesn't have is greyed out ("Not on this panel")
│   │   ├── Tap iPhone (NFC) ....... only while the panel is locked
│   │   ├── Log .................... what the selected panel's chip would be doing; "(sim)" marks
│   │   │                            simulated steps
│   │   └── Factory reset virtual Aptik erases every panel, device, name, password and pairing; demo
│   │                                devices back as they started
│   └── Build of Materials ......... "To print or mill" and "To purchase" for every panel in the home
│                                    (hardware/models/parts.json, the 3D viewer's list): knob parts
│                                    counted together, the box and plate by gang count; each row's
│                                    "View in 3D" opens the viewer with only that part on (?show=);
│                                    "View in 3D" up top shows the whole panel. In the viewer each
│                                    part says Save file (made) or Buy (bought; where comes later).
│                                    Follows + / − and + Add panel
├── Tabs, row 2: what Aptik is, below row 1's panes (opens on Works With)
│   ├── Works With ................. a card per plugin (each driver's PLUGIN dict, via plugins.json):
│   │                                the phone's icon for it, name, models, what it controls, how it
│   │                                connects and whether that's an official API or a workaround; then
│   │                                "Make a plugin": a prompt to copy for your AI
│   ├── UI/UX Considerations ....... Parker's list, "We have opinions" (his final text, verbatim): the dial
│   │                                for everyday things (speakers, sauna, grill), typing on the iPhone,
│   │                                scan (NFC coming), home network only, devices on every panel,
│   │                                three clicks, Master Volume
│   └── Run at home (web demo) ..... download and run it on your network: a prompt for your coding
│                                    agent (Copy copies exactly what's shown) or clone + ./run.sh
└── Keyboard ....................... ↑ ↓ turn · 1 2 3 focus a knob · M mute · hold L lock
```

## 6. The web demo (wip.computer; no server)

The same pages built as static files (`python3 tools/build_web_demo.py`; the
server also serves them at /web/), with `wallvol/web/virtual.js` answering the
API in the browser. Everything is virtual.

```
Web demo
├── Hero ........................... "Aptik, Model 1" / "The missing control knob for your home."; "Try the demo ↓" and
│                                    "Use virtual panel with your real devices →" (opens Run at home);
│                                    then left-aligned in one 680px column at 17 px: the hook ("Turn down
│                                    one AirPlay speaker…"), "Aptik has one, two, or three knobs…", Make
│                                    it yours, "We believe hardware should be as easy to change as
│                                    software…"
├── First visit .................... a factory-fresh panel (Hello. and its setup code) and every demo
│                                    device plugged in (locally they start unplugged)
├── Run at home tab ................ only in the web demo (see section 5)
├── Setup differences .............. the scan finds only plugged-in demo devices and says a web page
│                                    can't see your network; no Matter / HUUM / Traeger (no codes or
│                                    logins on a public page); no AirPlay password
├── Setup code on a real phone ..... opens the web demo on the phone (it can't reach this browser's panel);
│                                    locally, with --lan, it opens setup on the iPhone
├── Kept per browser ............... the home, what's plugged in and the tab survive a reload; Factory reset
│                                    clears the home
└── Everything else ................ as in section 5
```

Images: `images/` is rendered from the prototype (`python tools/render_images.py`);
`design/` holds the original mockups, including this three-quarter view, which
still shows the earlier framed screen:

![Aptik Model 1 three-quarter view (original mockup)](design/03-three-quarter-view.png)

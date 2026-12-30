// The panel's rules, with no page or network code: what a knob turn or push
// does, which screen shows, how a level is shown, how panels are named. The
// page (index.html) asks these functions and then draws; the ESP32 firmware
// will port them to C. tests/vectors/panel_logic.json holds the cases both
// must pass (tests/panel_logic_test.mjs runs them here; the firmware's own
// test will run the same file), so the page and the chip can't drift apart.
//
// Works as a plain <script> (window.PanelLogic) and as a Node module.

(function (root, make) {
  if (typeof module === 'object' && module.exports) module.exports = make();
  else root.PanelLogic = make();
})(typeof self !== 'undefined' ? self : this, () => {
  const STEP = 2;                                         // % per detent
  const ADJ = { brightness: [10, 100], dim: [0, 100] };   // Settings bars, allowed range in %
  const ADJ_STEP = 5;
  const UNKNOWN_START = 20;                               // a level we don't know yet starts quiet
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

  // Turning a knob on its device. knob: { control: 'level'|'temperature'|'switch',
  // startable, level (null = unknown), target, muted, savedLevel }.
  // Returns the knob's new { level, target, muted, savedLevel } and send: the level
  // to send to the device, or null when nothing changes on the device.
  function turn(knob, detents) {
    const out = { level: knob.level, target: knob.target, muted: knob.muted, savedLevel: knob.savedLevel, send: null };
    if (knob.startable) {                                 // sauna: the knob sets the target...
      out.target = clamp(knob.target + detents * STEP, 1, 100);
      if (knob.level > 0) { out.level = out.target; out.send = out.target; }   // ...live only while it's on
      return out;
    }
    let next;
    if (knob.control === 'switch') next = detents > 0 ? 100 : 0;   // right = on, left = off
    else {
      let base = knob.muted ? knob.savedLevel : knob.level;
      if (base === null || base === undefined) base = UNKNOWN_START;
      next = clamp(base + detents * STEP, 0, 100);
    }
    out.muted = false; out.savedLevel = null;
    if (next !== knob.level) { out.level = next; out.send = next; }
    return out;
  }

  // A double push: mute / unmute (on / off for switches; nothing for a sauna,
  // which starts and stops only with a long press)
  function mute(knob) {
    const out = { level: knob.level, muted: knob.muted, savedLevel: knob.savedLevel, send: null };
    if (knob.startable) return out;
    if (knob.control === 'switch') { out.level = knob.level > 0 ? 0 : 100; out.send = out.level; }
    else if (knob.muted) { out.muted = false; out.level = knob.savedLevel ?? UNKNOWN_START; out.savedLevel = null; out.send = out.level; }
    else { out.muted = true; out.savedLevel = knob.level ?? UNKNOWN_START; out.level = 0; out.send = 0; }
    return out;
  }

  // One tap on the main screen (a knob push, or the glass away from its controls): asleep, it
  // wakes; awake for a moment, it dims again. A tap right after waking (the cursor came over
  // it, a turn) keeps it awake. Setup codes and menus wait for input and don't dim this way.
  const TAP_SLEEP_AFTER_MS = 800;
  const tap = (awake, sinceWakeMs) => (!awake || sinceWakeMs < TAP_SLEEP_AFTER_MS ? 'wake' : 'sleep');

  // A knob with no device on a set-up panel shows "Add Device" and its own setup
  // code until one is added. p: { configured, adding, hasDevice, menuOpen, adjusting }
  const emptyKnob = p => !!p.configured && !p.adding && !p.hasDevice && !p.menuOpen && !p.adjusting;

  // Which screen shows: 'menu', 'adjust', 'setup' (a setup / Add Device code) or 'panel'.
  // An open menu wins, even over a setup code: three clicks open it from anywhere.
  function screen(p) {
    if (p.menuOpen) return 'menu';
    if (p.adjusting) return 'adjust';
    if (p.handoff) return 'handoff';    // a code for the iPhone (Change names): scan it, or tap later
    if (!p.configured || p.adding || emptyKnob(p)) return 'setup';
    return 'panel';
  }

  // What a knob push does. p: { configured, locked, codeOpen, menuOpen, adjusting,
  // adding, focus, addKnob, hasDevice }; clicks: how many pushes came close together
  // (counted everywhere but the keypad). Three clicks open the MENU from any screen,
  // setup codes included; only a locked panel keeps them for its code.
  function push(p, clicks = 1) {
    if (p.configured && (p.locked || p.codeOpen)) return 'code';             // enter the highlighted key
    if (p.menuOpen || p.adjusting) {
      if (clicks >= 3) return 'menu-top';
      if (clicks === 2) return 'menu-back';
      return p.menuOpen ? 'menu-pick' : 'adjust-save';
    }
    if (p.handoff) return clicks >= 3 ? 'menu' : 'handoff-cancel';           // a push puts the code away
    if (!p.configured) return clicks >= 3 ? 'menu' : 'setup-this-knob';     // the setup code switches to this knob
    if (p.adding) return clicks >= 3 ? 'menu' : p.focus === p.addKnob ? 'add-cancel' : 'add-this-knob';
    if (!p.hasDevice) return clicks >= 3 ? 'menu' : 'wake-code';             // never picks a device for it
    if (clicks === 2) return 'mute';
    if (clicks >= 3) return 'menu';
    return 'wake';
  }

  // How a device's 0-100 level is shown. sp: { control, unit, min, max }; units 'F' or 'C'
  const temp = (sp, f, units) => units === 'C' && (!sp || sp.unit === '°F') ? (f - 32) * 5 / 9 : f;
  function shown(sp, level, units = 'F') {
    if (level === null || level === undefined) return { text: '--', unit: '' };
    if (sp && sp.control === 'switch') return { text: level > 0 ? 'ON' : 'OFF', unit: '' };
    if (sp && sp.control === 'temperature') return { text: String(Math.round(temp(sp, sp.min + level / 100 * (sp.max - sp.min), units))), unit: '°' };
    return { text: String(Math.round(level)), unit: '' };
  }

  // Settings → Brightness / Dim Brightness: turning moves 5 %, tapping the bar sets it
  const adjustTurn = (key, value, detents) => clamp(value + Math.sign(detents) * ADJ_STEP, ...ADJ[key]);
  const adjustAt = (key, fraction) => clamp(Math.round(clamp(fraction, 0, 1) * 100 / ADJ_STEP) * ADJ_STEP, ...ADJ[key]);

  // A panel's name everywhere: its own name (where it's mounted, e.g. "Kitchen
  // wall"), or "Wall Panel N" (index from 0). Never borrowed from what its knobs
  // control: the panel, a device's location and a knob's target are different things.
  const panelLabel = (panel, index) => panel.name || `Wall Panel ${index + 1}`;
  // Its knob count, shown beside the name on its pill: "1 Knob", "2 Knobs"
  const knobsLabel = n => `${n} Knob${n === 1 ? '' : 's'}`;

  // The setup page the phone opens for a panel's code
  function setupQuery(panelId, { adding = false, empty = false, addKind = null, knob = 0 } = {}) {
    const add = adding || empty;
    return `?panel=${encodeURIComponent(panelId)}${add ? '&mode=add' : ''}${adding && addKind ? `&kind=${addKind}` : ''}&knob=${knob}`;
  }

  // The setup screen's greeting: step 0 is the first (English); every third is
  // English; the others go through the other languages in order. count includes English.
  function helloIndex(step, count) {
    if (step % 3 === 0) return 0;
    const others = step - Math.floor(step / 3);            // how many non-English shown so far, this one included
    return (others - 1) % (count - 1) + 1;
  }

  return { STEP, ADJ, ADJ_STEP, TAP_SLEEP_AFTER_MS, tap, turn, mute, emptyKnob, screen, push, shown, temp, adjustTurn, adjustAt, panelLabel, knobsLabel, setupQuery, helloIndex };
});

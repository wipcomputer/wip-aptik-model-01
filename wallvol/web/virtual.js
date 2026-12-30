// The web demo: the panel's software running in the browser, with the demo
// devices only. It replaces api.js in the web build (tools/build_web_demo.py)
// and answers the pages' /api calls the way wallvol/server.py does, so
// index.html, setup.html and unlock.html run unchanged. A web page can't see
// the visitor's home network, so the only devices are the demo devices (the
// same list as wallvol/drivers/sim.py): all plugged in at first, so setup's
// scan finds them on the virtual network; unplug one to take it off. Nothing here
// talks to a real device or leaves the browser; the home is kept in this
// browser's storage so a reload (or the 3D viewer and back) keeps it.
//
// Keep it in step with server.py: the same responses, the same chip log lines.
// tests/web_demo_test.py clicks through it.

// On the local server the web demo shares an address with the real panel
// (/web/ next to /local), and so the browser's storage: keep the web demo's
// keys apart ("wallvol.web.*"), so it can't change the real panel's settings
// or the iPhone's unlock key.
(() => {
  const k = key => typeof key === 'string' && key.startsWith('wallvol.') && !key.startsWith('wallvol.web.') ? 'wallvol.web.' + key.slice(8) : key;
  const S = Storage.prototype, get = S.getItem, set = S.setItem, del = S.removeItem;
  S.getItem = function (key) { return get.call(this, k(key)); };
  S.setItem = function (key, value) { return set.call(this, k(key), value); };
  S.removeItem = function (key) { return del.call(this, k(key)); };
})();

const TOKEN = 'virtual';          // the pages put it in the setup QR link; nothing checks it here
window.WALLVOL_VIRTUAL = true;

(() => {
  const STORE_KEY = 'wallvol.virtual.v4';   // v1 had a sample home; v2 had Living Room / Den; v3 started unplugged
  const AMBIENT = 70;            // °F, a cold sauna or grill
  const HEAT_PER_S = 2;          // °F per second: faster than a real sauna, so you can watch it
  const SESSION_S = 3 * 3600;    // HUUM's default session
  const RETRY_S = [2, 4, 8, 16, 30];

  // What each kind of device is, like each driver's display() in wallvol/drivers/sim.py
  const KINDS = {
    'sim-light': { brand: 'Simulated light', control: 'switch', unit: '' },
    'sim-speaker': { brand: 'Simulated speaker', audio: true, start: 30 },
    'sim-dimmer': { brand: 'Simulated dimmer', start: 60 },
    'sim-sauna': { brand: 'Simulated sauna', control: 'temperature', unit: '°F', min: 110, max: 195, startable: true, heater: true },
    'sim-grill': { brand: 'Simulated grill', control: 'temperature', unit: '°F', min: 165, max: 500, heater: true },
  };
  const kind = d => KINDS[d] || {};
  const display = d => {
    const k = kind(d);
    return { control: k.control || 'level', unit: k.unit ?? '%', min: k.min ?? 0, max: k.max ?? 100,
             brand: k.brand || d, startable: !!k.startable };
  };
  const slug = s => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');

  // The demo devices: wallvol/drivers/sim.py DEVICES, same names, hosts and models
  const DEMO = [
    ['Den', 'sim-speaker', 'demo:den', 'HomePod'],
    ['Kitchen', 'sim-speaker', 'demo:kitchen', 'HomePod mini'],
    ['Studio', 'sim-speaker', 'demo:studio', 'Syng Cell Alpha'],
    ['Bedroom', 'sim-speaker', 'demo:bedroom', 'Sonos Five'],
    ['Sauna', 'sim-sauna', 'demo:sauna', 'HUUM sauna'],
    ['Backyard', 'sim-grill', 'demo:grill', 'Traeger grill'],
    ['Outside Light', 'sim-light', 'demo:outside-light', 'Matter plug'],
    ['Kitchen Lights', 'sim-dimmer', 'demo:kitchen-lights', 'Matter dimmer'],
  ];
  const demoId = host => 'demo-' + host.split(':')[1];
  const demoEntry = ([name, driver, host, model]) => ({ id: demoId(host), name, room: name, driver, host, model, simulated: true });
  const UNPLUGGED = 'ConnectionError: no route to host (the demo device is unplugged)';

  // A new visitor's home: a factory-fresh panel and every demo device plugged in
  function freshHome() {
    return { household: { speakers: [], units: 'F' }, panels: [{ id: 'panel-1', knobs: [{ active: null }] }], scanned: [], dev: {} };
  }

  class Home {
    constructor() {
      let saved = null;
      try { saved = JSON.parse(localStorage.getItem(STORE_KEY) || 'null'); } catch {}
      this.s = saved && saved.panels ? saved : freshHome();
      this.runtime = {};              // per panel: chip log and device links (not saved: a reload is a reboot)
      this.nonces = {}; this.codeFails = {};
      for (const p of this.s.panels) this.boot(p);
      this.save();
      setInterval(() => this.tick(), 1000);
    }
    save() { try { localStorage.setItem(STORE_KEY, JSON.stringify(this.s)); } catch {} }

    // ---- the virtual devices themselves ----
    dev(e) {
      const d = this.s.dev[e.id] || (this.s.dev[e.id] = { level: kind(e.driver).start || 0, plugged: true });   // all on at first
      if (kind(e.driver).heater && d.temp === undefined) { d.temp = AMBIENT; d.at = Date.now(); }
      return d;
    }
    // Heaters move toward the target (or cool off) over time, like sim.py's _SimHeater
    heat(e) {
      const d = this.dev(e), k = display(e.driver), now = Date.now();
      const goal = d.level > 0 ? k.min + d.level / 100 * (k.max - k.min) : AMBIENT;
      const step = Math.min(Math.abs(goal - d.temp), (now - d.at) / 1000 * HEAT_PER_S);
      d.temp += goal > d.temp ? step : -step; d.at = now;
      return d;
    }
    reading(e) {
      if (e.driver === 'master') return null;
      if (!kind(e.driver).heater) return null;
      const d = this.heat(e), r = { now: Math.round(d.temp) };
      if (kind(e.driver).startable && d.level > 0 && d.ends) { r.ends = d.ends; r.starts = d.ends - SESSION_S; }
      return r;
    }
    setLevel(e, level) {
      const d = this.dev(e);
      if (kind(e.driver).heater) this.heat(e);
      if (kind(e.driver).startable) {
        if (level > 0 && !(d.level > 0)) d.ends = Math.floor(Date.now() / 1000) + SESSION_S;
        else if (level <= 0) delete d.ends;
      }
      d.level = level;
    }

    // ---- a panel: chip log, links, state (server.py Panel) ----
    rt(p) { return this.runtime[p.id] || (this.runtime[p.id] = { lines: [], next: 0, boot: performance.now(), links: {} }); }
    chip(p, tag, msg, level = 'I', sim = false) {
      const r = this.rt(p), ms = Math.round(performance.now() - r.boot);
      r.lines.push({ n: r.next++, level, text: `${level} (${ms}) ${tag}: ${msg}${sim ? ' (sim)' : ''}` });
      if (r.lines.length > 400) r.lines.shift();
    }
    panel(id) { return this.s.panels.find(p => p.id === id); }
    configured(p) { return p.knobs.some(k => k.active); }
    speakers() { return this.s.household.speakers; }
    find(id) { return this.speakers().find(s => s.id === id); }
    audio() { return this.speakers().filter(s => kind(s.driver).audio); }
    hasMaster() { return this.audio().length >= 2; }
    boot(p) {
      const r = this.rt(p);
      r.boot = performance.now(); r.links = {};
      this.chip(p, 'boot', 'Aptik Model 1, firmware 0.1.0 (prototype)');
      if (this.configured(p)) {
        const knobs = p.knobs.map((k, i) => `knob ${i + 1}: ${(this.find(k.active || '') || {}).room || 'not set'}`).join(', ');
        this.chip(p, 'nvs', `settings: ${knobs}; home devices: ${this.speakers().map(s => s.room).join(', ')}`);
        this.chip(p, 'wifi', 'connected, IP 192.168.1.50 (virtual home)', 'I', true);
        this.connectAll(p);
      } else {
        this.chip(p, 'nvs', 'no settings: factory fresh');
        this.chip(p, 'ble', 'advertising as "Aptik Model 1", waiting for setup', 'I', true);
        this.chip(p, 'display', 'screen 05 SETUP: showing setup code');
      }
    }
    connectAll(p) {
      this.rt(p).links = {};
      if (!this.configured(p)) return;
      for (const e of this.speakers()) this.addLink(p, e);
    }
    addLink(p, e) {
      const links = this.rt(p).links;
      links[e.id] = { connected: false, error: null, retry: 0, tries: 0 };
      this.tryConnect(p, e);
    }
    tryConnect(p, e) {
      const l = this.rt(p).links[e.id];
      if (!l) return;
      this.chip(p, e.driver, `connecting to ${e.name} at ${e.host}`);
      if (this.dev(e).plugged) {
        Object.assign(l, { connected: true, error: null, tries: 0 });
        this.chip(p, e.driver, `${e.room}: connected, volume ${Math.round(this.dev(e).level)}`);
      } else {
        const wait = RETRY_S[Math.min(l.tries, RETRY_S.length - 1)];
        Object.assign(l, { connected: false, error: UNPLUGGED, retry: Date.now() + wait * 1000 });
        l.tries++;
        this.chip(p, e.driver, `${e.room}: connect failed: ${l.error}; retry in ${wait} s`, 'W');
      }
    }
    // Once a second: unplugged devices drop, plugged-in ones reconnect (server.py Link._keep_connected)
    tick() {
      for (const p of this.s.panels) {
        if (!this.configured(p)) continue;
        for (const e of this.speakers()) {
          const l = this.rt(p).links[e.id];
          if (!l) continue;
          if (l.connected && !this.dev(e).plugged) {
            Object.assign(l, { connected: false, error: UNPLUGGED, retry: Date.now() + 2000, tries: 0 });
            this.chip(p, e.driver, `${e.room}: lost connection: ${l.error}`, 'E');
          } else if (!l.connected && Date.now() >= l.retry) this.tryConnect(p, e);
        }
      }
      this.save();
    }
    link(p, knob) {
      if (knob < 0 || knob >= p.knobs.length) return null;
      const id = p.knobs[knob].active;
      if (id === 'master') return this.hasMaster() ? { master: true } : null;
      const l = this.rt(p).links[id || ''];
      return l ? { ...l, e: this.find(id) } : null;
    }
    members(p) { return this.audio().filter(e => (this.rt(p).links[e.id] || {}).connected); }
    masterConnected(p) { return this.members(p).length > 0; }
    volumeOf(p, l) {
      if (l.master) { const v = this.members(p).map(e => this.dev(e).level); return v.length ? Math.max(...v) : null; }
      return this.dev(l.e).level;
    }
    describe(e) {
      if (e.driver === 'master') return { id: 'master', name: 'Master Volume', room: 'Master Volume', driver: 'master', control: 'level', unit: '%', min: 0, max: 100, brand: 'All speakers', startable: false };
      return { id: e.id, name: e.name, room: e.room, location: e.location || e.room, driver: e.driver, ...display(e.driver), ...(e.model ? { brand: e.model } : {}) };
    }
    state(p) {
      const knobs = p.knobs.map((k, i) => {
        const l = this.link(p, i);
        const connected = !!l && (l.master ? this.masterConnected(p) : l.connected);
        const reading = !connected ? null : l.master ? { text: `${this.members(p).length} SPEAKERS` } : this.reading(l.e);
        return { speaker: l ? this.describe(l.master ? { driver: 'master' } : l.e) : null, connected,
                 volume: connected ? this.volumeOf(p, l) : null, reading, error: l && !l.master ? l.error : null };
      });
      const entries = this.configured(p) ? this.speakers() : [];
      const conn = e => !!(this.rt(p).links[e.id] || {}).connected;
      const devices = [
        ...entries.filter(e => kind(e.driver).audio).map(e => ({ ...this.describe(e), connected: conn(e) })),
        ...(this.hasMaster() && this.configured(p) ? [{ ...this.describe({ driver: 'master' }), connected: this.masterConnected(p) }] : []),
        ...entries.filter(e => !kind(e.driver).audio).map(e => ({ ...this.describe(e), connected: conn(e) })),
      ];
      const first = knobs[0] || {};
      return { id: p.id, configured: this.configured(p), locked: !!p.locked, has_passcode: !!p.passcode,
               screen: { brightness: 100, dim: 30, ...(p.screen || {}) }, auto_update: p.auto_update ?? true, name: p.name || null,
               knobs, devices, speaker: first.speaker, connected: !!first.connected, volume: first.volume ?? null, error: first.error ?? null };
    }
    addPanel() {
      let n = 1;
      while (this.panel(`panel-${n}`)) n++;
      const p = { id: `panel-${n}`, knobs: [{ active: null }] };
      this.s.panels.push(p); this.boot(p);
      return p;
    }
    unlockKey(p) {
      if (!p.unlock_key) p.unlock_key = [...crypto.getRandomValues(new Uint8Array(32))].map(b => b.toString(16).padStart(2, '0')).join('');
      this.chip(p, 'ble', "sent this panel's unlock key to the iPhone (kept in its Keychain)", 'I', true);
      return p.unlock_key;
    }
    takePasscode(p, body) {
      const c = String(body.passcode || '');
      if (/^\d{4}$/.test(c)) { p.passcode = c; this.chip(p, 'nvs', "saved the panel's unlock code (hashed)"); }
    }
    // A device was added on panel p: p connects (or adds it), every other set-up panel syncs it
    added(p, entries, first, verb = 'added') {
      if (first) this.connectAll(p); else for (const e of entries) this.addLink(p, e);
      for (const o of this.s.panels) {
        if (o === p || !this.configured(o)) continue;
        for (const e of entries) this.addLink(o, e);
        this.chip(o, 'sync', `${verb} ${entries.map(e => `"${e.room}"`).join(', ')} from ${p.id}; knobs unchanged`);
      }
    }
    plug(hosts, plugged) {
      for (const host of hosts) {
        const e = this.find(demoId(host)) || demoEntry(DEMO.find(d => d[2] === host));
        this.dev(e).plugged = plugged;
        for (const p of this.s.panels) {
          const l = this.rt(p).links[e.id];
          if (!l) continue;
          if (plugged && !l.connected) { l.tries = 0; this.tryConnect(p, e); }
          else if (!plugged && l.connected) {
            Object.assign(l, { connected: false, error: UNPLUGGED, retry: Date.now() + 2000, tries: 0 });
            this.chip(p, e.driver, `${e.room}: lost connection: ${l.error}`, 'E');
          }
        }
      }
    }
    addToHome(e) {
      const isNew = !this.find(e.id);
      this.s.household.speakers = [...this.speakers().filter(s => s.id !== e.id), e];
      return isNew;
    }

    // ---- the API (server.py make_app routes) ----
    async handle(method, path, body) {
      const url = new URL(path, 'http://virtual');
      const parts = url.pathname.split('/').filter(Boolean).map(decodeURIComponent);   // api, panels, ID, ...
      const ok = (j = {}) => [200, { ok: true, ...j }];
      const fail = (status, error, extra = {}) => [status, { ok: false, error, ...extra }];
      const s = this.s;
      if (parts[1] === 'units' && method === 'POST') {
        s.household.units = String(body.units || 'F').toUpperCase().startsWith('C') ? 'C' : 'F';
        for (const p of s.panels) this.chip(p, 'nvs', `temperatures in °${s.household.units}`);
        return ok({ units: s.household.units });
      }
      if (parts[1] === 'start-over') {
        s.household = { speakers: [], units: 'F' }; s.panels = [{ id: 'panel-1', knobs: [{ active: null }] }];
        s.scanned = []; s.dev = {}; this.runtime = {};
        this.boot(s.panels[0]);
        return ok();
      }
      if (parts[1] === 'devices' && parts[3] === 'rename') {
        const clean = v => String(v || '').replace(/[\x00-\x1f\x7f]+/g, ' ').trim().slice(0, 24);
        const name = clean(body.name), location = clean(body.location);
        if (!name && !location) return fail(400, 'Enter a name');
        const e = this.find(parts[2]);
        if (!e) return [404, 'no such device'];
        if (!e.location) e.location = e.room;                // a device keeps its first name as its location
        if (name) e.name = e.room = name;
        if (location) e.location = location;
        for (const p of s.panels) this.chip(p, 'nvs', `renamed a device to "${e.room}" in "${e.location}"`);
        return ok();
      }
      if (parts[1] === 'demo') {
        if (method === 'POST') {
          const hosts = DEMO.map(d => d[2]).filter(h => parts[2] === 'all' || demoId(h) === parts[2]);
          if (!hosts.length) return fail(404, 'no such demo device');
          this.plug(hosts, !!body.plugged);
          return ok();
        }
        return [200, { devices: DEMO.map(d => {
          const e = demoEntry(d), home = this.find(e.id), dev = this.dev(home || e), k = display(e.driver);
          return { id: e.id, name: e.name, room: home ? home.room : e.name, location: (home && home.location) || e.name,   // the card's title
                   model: e.model, driver: e.driver, ...k, brand: e.model,
                   audio: !!kind(e.driver).audio, plugged: dev.plugged, set_up: !!home, level: dev.level,
                   reading: dev.plugged ? this.reading(home || e) : null };
        }) }];
      }
      if (parts[1] !== 'panels') return [404, 'not found'];
      if (parts.length === 2) {
        if (method === 'POST') return [200, this.state(this.addPanel())];
        return [200, { panels: s.panels.map(p => this.state(p)), setup_url: new URL('setup.html', location.href).href.split('?')[0], units: s.household.units }];
      }
      const p = this.panel(parts[2]);
      if (!p) return [404, 'no such panel'];
      const action = parts.slice(3).join('/');
      const chip = (...a) => this.chip(p, ...a);
      // A locked panel refuses whatever would change it, as server.py's lock_middleware does:
      // only unlocking, locking again and what changes nothing get through
      if (p.locked && method !== 'GET' && !['unlock', 'unlock-code', 'screen', 'event'].includes(action)
          && !(action === 'lock' && body.locked)) {
        chip('lock', `refused while locked: ${method} ${action || 'panel'}`, 'W');
        return fail(423, 'locked');
      }
      switch (action) {
        case '':
          if (method === 'DELETE') {
            s.panels = s.panels.filter(x => x !== p); delete this.runtime[p.id];
            if (!s.panels.length) this.addPanel();
            return ok();
          }
          return [200, this.state(p)];
        case 'volume': {
          const level = Math.max(0, Math.min(100, +body.level)), knob = +(body.knob || 0);
          const l = this.link(p, knob);
          const connected = l && (l.master ? this.masterConnected(p) : l.connected);
          if (!connected) return fail(503, (l && l.error) || 'not connected');
          const ms = l.master ? 30 + Math.round(Math.random() * 40) : (kind(l.e.driver).audio ? 25 : 120) + Math.round(Math.random() * 40);
          if (l.master) {
            const m = this.members(p), levels = m.map(e => this.dev(e).level), loudest = Math.max(0, ...levels);
            if (loudest > 0) p.ratios = Object.fromEntries(m.map((e, i) => [e.id, levels[i] / loudest]));
            for (const e of m) this.setLevel(e, Math.max(0, Math.min(100, level * ((p.ratios || {})[e.id] ?? 1))));
          } else this.setLevel(l.e, level);
          const room = l.master ? 'Master Volume' : l.e.room, drv = l.master ? 'master' : l.e.driver;
          chip(drv, `knob ${knob + 1} → ${room}: set_level(${Math.round(level)}) ok in ${ms} ms`);
          return ok({ level, ms });
        }
        case 'event': chip('input', body.event || '?'); return ok();
        case 'reset':
          for (const k of p.knobs) k.active = null;
          delete p.unlock_key; delete p.passcode; delete p.locked; delete p.name;   // its name is asked again in setup
          chip('nvs', "factory reset: erased this panel's Wi-Fi and settings (the home's speakers stay on other panels)");
          this.boot(p);
          return ok();
        case 'select': {
          const id = body.speaker, knob = +(body.knob || 0);
          const target = id === 'master' ? (this.hasMaster() ? { room: 'Master Volume', driver: 'master' } : null) : (this.rt(p).links[id] && this.find(id));
          if (!target || knob < 0 || knob >= p.knobs.length) return [404, 'no such device or knob on this panel'];
          p.knobs[knob].active = id;
          chip('nvs', `knob ${knob + 1} now controls "${target.room}" (${target.driver})`);
          return ok();
        }
        case 'knobs': {
          const n = Math.max(1, Math.min(3, +body.count));
          p.knobs = [...p.knobs, ...Array.from({ length: n }, () => ({ active: null }))].slice(0, n);
          chip('hw', `${n} knob(s) + screen (${n + 1}-gang plate)`);
          return ok({ knobs: n });
        }
        case 'lock': p.locked = !!body.locked; chip('lock', p.locked ? 'locked (knob held)' : 'unlocked (knob held)'); return ok({ locked: p.locked });
        case 'screen':
          p.screen = p.screen || { brightness: 100, dim: 30 };
          if (body.brightness != null) p.screen.brightness = Math.max(10, Math.min(100, Math.round(body.brightness)));
          if (body.dim != null) p.screen.dim = Math.max(0, Math.min(100, Math.round(body.dim)));
          chip('lcd', `backlight ${p.screen.brightness} % awake, ${p.screen.dim} % dimmed`);
          return ok({ screen: p.screen });
        case 'name': {
          const name = String(body.name || '').replace(/[\x00-\x1f\x7f]+/g, ' ').trim().slice(0, 24);
          if (name) p.name = name; else delete p.name;
          chip('nvs', name ? `panel name: "${name}"` : 'panel name cleared');
          return ok({ name: name || null });
        }
        case 'auto-update':
          p.auto_update = !!body.on;
          chip('ota', p.auto_update ? 'auto update on: checks the firmware releases daily, installs at night' : 'auto update off: new firmware only when installed from the app', 'I', true);
          return ok({ auto_update: p.auto_update });
        case 'set-code': {
          const code = String(body.code || '');
          if (p.locked) return fail(403, 'unlock first');
          if (!/^\d{4}$/.test(code)) return fail(400, '4 digits');
          p.passcode = code; chip('nvs', 'unlock code set on the panel (hashed)');
          return ok();
        }
        case 'unlock-code': {
          const code = String(body.code || ''), [fails, until, strikes = 0] = this.codeFails[p.id] || [0, 0, 0];
          if (Date.now() < until) return fail(429, 'locked out', { wait: Math.ceil((until - Date.now()) / 1000) });
          if (!p.passcode) return fail(403, 'no code set');
          if (code === p.passcode) { delete this.codeFails[p.id]; p.locked = false; chip('lock', 'unlock code accepted: unlocked'); return ok(); }
          // 30 s after five wrong codes, doubling each lockout after (up to an hour), as server.py
          const f = fails + 1, wait = f >= 5 ? Math.min(30 * 2 ** strikes, 3600) : 0;
          this.codeFails[p.id] = wait ? [0, Date.now() + wait * 1000, strikes + 1] : [f, 0, strikes];
          chip('lock', `wrong unlock code (${f} of 5)` + (wait ? `; locked out for ${wait} s` : ''), 'W');
          return fail(403, 'wrong code', { wait });
        }
        case 'unlock': {
          chip('nfc', 'iPhone read the unlock tag; app opened, Face ID passed', 'I', true);
          const ts = +(body.ts || 0), nonce = String(body.nonce || ''), sig = String(body.sig || '');
          let reason = null;
          if (!p.unlock_key) reason = 'this panel has no paired iPhone (set it up again from the iPhone)';
          else if (Math.abs(Date.now() / 1000 - ts) > 60) reason = 'the unlock message is too old';
          else if (!nonce || this.nonces[nonce]) reason = 'the unlock message was already used';
          else {
            const key = await crypto.subtle.importKey('raw', new Uint8Array(p.unlock_key.match(/../g).map(h => parseInt(h, 16))),
                                                      { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
            const mac = await crypto.subtle.sign('HMAC', key, new TextEncoder().encode(`${p.id}|${ts}|${nonce}`));
            const hex = [...new Uint8Array(mac)].map(b => b.toString(16).padStart(2, '0')).join('');
            if (hex !== sig) reason = "the signature doesn't match (wrong iPhone or key)";
          }
          if (reason) { chip('lock', `unlock refused: ${reason}`, 'W'); return fail(403, reason[0].toUpperCase() + reason.slice(1) + '.'); }
          this.nonces[nonce] = Date.now(); p.locked = false;
          chip('lock', 'signed unlock verified (HMAC-SHA256, fresh, unused): unlocked');
          return ok();
        }
        case 'log': return [200, this.rt(p).lines.filter(l => l.n >= +(url.searchParams.get('since') || 0))];
        case 'setup/begin':
          chip('ble', 'iPhone connected over Bluetooth (AccessorySetupKit)', 'I', true);
          chip('prov', 'received Wi-Fi network and password from the iPhone', 'I', true);
          chip('wifi', 'connected, IP 192.168.1.50 (virtual home)', 'I', true);
          return ok();
        case 'setup/scan': {
          chip('mdns', 'browsing for _sonos._tcp, _airplay._tcp, _syng._tcp');
          await new Promise(r => setTimeout(r, 900));          // a scan takes a moment
          const found = DEMO.map(demoEntry).filter(e => this.dev(e).plugged);
          s.scanned = found;
          const home = new Set(this.speakers().map(e => e.id));
          for (const f of found) chip('mdns', `found ${f.driver} "${f.name}" at ${f.host}`);
          chip('mdns', `${found.length} devices found`);
          return [200, found.map(f => ({ ...f, room: (this.find(f.id) || f).room, location: (this.find(f.id) || {}).location || null, brand: f.model,
                                         set_up: home.has(f.id), needs_password: false, password_saved: false }))];
        }
        case 'setup/finish': {
          const sc = (s.scanned || []).find(x => x.id === body.speaker);
          if (!sc) return fail(404, 'Unknown speaker. Scan again.');
          const known = this.find(sc.id);
          const e = known ? { ...known } : { ...sc };
          e.room = String(body.room || '').replace(/[\x00-\x1f\x7f]+/g, ' ').trim().slice(0, 24) || e.room;   // cleaned like a rename
          const where = String(body.location || '').replace(/[\x00-\x1f\x7f]+/g, ' ').trim().slice(0, 24);
          if (where) e.location = where;                         // where it is: the setup page suggests the panel's location
          const isNew = this.addToHome(e), first = !this.configured(p);
          // knob: null adds it to the home only (add devices one by one, then drop them on knobs)
          const assign = body.knob !== null && body.knob !== undefined;
          if (assign) {
            const knob = Math.max(0, Math.min(+body.knob || 0, p.knobs.length - 1));
            p.knobs[knob].active = e.id;
            chip('nvs', `knob ${knob + 1} now controls "${e.room}" (${e.driver})`);
          } else chip('nvs', `added "${e.room}" (${e.driver}) to the home; on no knob yet`);
          this.added(p, [e], assign && first, isNew ? 'added' : 'updated');   // this panel connects; the others sync it
          this.takePasscode(p, body);
          return ok({ unlock_key: this.unlockKey(p) });
        }
        case 'setup/matter':
        case 'setup/account':
          return fail(400, 'Matter devices and HUUM or Traeger accounts are added when you run it at home.');
      }
      return [404, 'not found'];
    }
  }

  // The phone frame (setup, unlock) is an iframe of the same site: it uses the panel page's home
  let home = null;
  try { if (window.parent !== window && window.parent.WallvolVirtualHome) home = window.parent.WallvolVirtualHome; } catch {}
  if (!home) home = window.WallvolVirtualHome = new Home();

  const plainFetch = window.fetch.bind(window);
  window.fetch = async (url, opts = {}) => {
    if (typeof url !== 'string' || !url.startsWith('/api/')) return plainFetch(url, opts);
    const method = (opts.method || 'GET').toUpperCase();
    let body = {};
    try { body = opts.body ? JSON.parse(opts.body) : {}; } catch {}
    await new Promise(r => setTimeout(r, 15));      // like a request to the chip
    const [status, data] = await home.handle(method, url, body);
    home.save();
    const text = typeof data === 'string' ? data : JSON.stringify(data);
    return new Response(text, { status, headers: { 'Content-Type': typeof data === 'string' ? 'text/plain' : 'application/json' } });
  };

  // ---- On the panel page: what this is, and how to run it at home ----
  if (window.parent !== window) return;
  // What a visitor pastes into their coding agent. The Copy button copies
  // exactly this text, as shown: no hidden instructions.
  const PROMPT = `I'd like to try the Aptik Model 1 wall panel on my home network. It's open source:
https://github.com/wipcomputer/wip-aptik-model-01

Please read its README and AGENTS.md, then tell me what it installs and what
it will do on my network. Wait for my OK before installing or running anything.`;
  // The tagline (Parker): "The missing control knob.", erased and "...for your home." typed in full; then
  // only what comes after "for your " is replaced (partner's iPhone, iPhone); then it's all erased and
  // "The missing control knob." typed again, and stays. Timings from wip.computer: 95 ms a letter typed,
  // 53 ms erased, 2.2 s held.
  const TAGLINE_TYPES = false;   // Parker, 2026-10-16: off for now ("keep it stubbed in, just don't play it")
  const FOR_YOUR = 'The missing control knob for your ';
  const TAGLINES = ['The missing control knob.', FOR_YOUR + 'home.', FOR_YOUR + "partner's iPhone.", FOR_YOUR + 'iPhone.',
                    'The missing control knob.'];
  function typeTagline(el) {
    const last = TAGLINES[TAGLINES.length - 1];
    el.setAttribute('aria-label', last);           // read once, as it ends; the typing is only a look
    if (!TAGLINE_TYPES || matchMedia('(prefers-reduced-motion: reduce)').matches) { el.textContent = last; return; }
    el.innerHTML = '<span class="tagline-slot" aria-hidden="true"><span class="tagline-ghost"></span>'
      + '<span class="tagline-typed"><span class="tagline-text"></span><span class="tagline-caret"></span></span></span>';
    const ghost = el.querySelector('.tagline-ghost'), text = el.querySelector('.tagline-text'), caret = el.querySelector('.tagline-caret');
    const sleep = ms => new Promise(r => setTimeout(r, ms));
    const show = (line, upto) => { ghost.textContent = line; text.textContent = line.slice(0, upto); };
    (async () => {
      show(TAGLINES[0], TAGLINES[0].length);
      await sleep(2600);
      for (let i = 1; i < TAGLINES.length; i++) {
        const from = TAGLINES[i - 1], to = TAGLINES[i];
        const keep = from.startsWith(FOR_YOUR) && to.startsWith(FOR_YOUR) ? FOR_YOUR.length : 0;   // just the ending, or all
        for (let n = from.length; n > keep; n--) { show(from, n - 1); await sleep(53); }
        await sleep(200);
        for (let n = keep; n < to.length; n++) { show(to, n + 1); await sleep(95); }
        if (i < TAGLINES.length - 1) await sleep(2200);
      }
      caret.classList.add('calm');                  // done: the last line stays, the caret breathes
    })();
  }
  addEventListener('DOMContentLoaded', () => {
    if (!document.getElementById('plate')) return;
    const css = document.createElement('style');
    css.textContent = `
      .athome { width: 100%; color: #444; font-size: 17px; line-height: 1.65; }
      /* the hero's copy reads like wip.computer's letter: left-aligned, one 680px column, all one size */
      .hero .hero-sub, .yours { max-width: 680px; margin: 0 auto 22px; text-align: center; color: #444; font-size: 17px; line-height: 1.65; text-wrap: pretty; }
      .yours { margin-bottom: 40px; }
      .yours h2 { font: inherit; font-weight: 600; color: var(--text); margin: 0; }
      .yours b { font-weight: 600; color: var(--text); }     /* a heading run into its sentence */
      .yours p { margin: 0 0 22px; }
      .yours p:last-child { margin-bottom: 0; }
      /* The tagline types and rotates like wip.computer's hero (its app.js and styles.css): a slot as
         wide as the line being typed, so the text grows from a fixed edge, and a thin blinking caret */
      .tagline-slot { display: inline-grid; text-align: left; vertical-align: baseline; }
      .tagline-slot > * { grid-area: 1 / 1; white-space: nowrap; }
      .tagline-ghost { visibility: hidden; }
      .tagline-caret { display: inline-block; width: 1px; height: .85em; margin-left: 2px; vertical-align: -.08em;
                       background: currentColor; animation: tagline-blink 1.2s infinite; }
      .tagline-caret.calm { animation: tagline-pulse 2.6s ease-in-out infinite; }
      @keyframes tagline-blink { 0%, 49% { opacity: 1; } 50%, 100% { opacity: 0; } }
      @keyframes tagline-pulse { 0%, 100% { opacity: 1; } 50% { opacity: .28; } }
      @media (prefers-reduced-motion: reduce) { .tagline-caret { animation: none; } }
      /* the intro is for a home with nothing set up yet (Parker): gone once a device is, back after a factory reset */
      body.home-set-up #heroCtas, body.home-set-up #heroWhat, body.home-set-up #yours { display: none; }
      .athome h3 { font-size: 24px; font-weight: 600; letter-spacing: -0.02em; color: var(--text); margin: 8px 0 12px; }
      .athome h4 { font-size: 20px; font-weight: 600; letter-spacing: -0.01em; color: var(--text); margin: 32px 0 8px; }
      .athome p { margin: 0 0 14px; }
      .athome pre { margin: 0; padding: 16px 18px; border-radius: 12px; background: rgba(127,127,127,.08); color: var(--text);
                    font: 14px/1.6 ui-monospace, "SF Mono", Menlo, monospace; white-space: pre-wrap; overflow-wrap: anywhere; }
      .athome .row { display: flex; gap: 10px; margin-top: 12px; align-items: center; flex-wrap: wrap; }
      .athome .done { font-size: 14px; color: var(--muted-text); }
      .athome code { font: 15px ui-monospace, "SF Mono", Menlo, monospace; }
    `;
    document.head.appendChild(css);

    // The hero: what this page is, and the two ways forward
    document.title = 'Aptik, Model 1 - Web Demo';
    typeTagline(document.getElementById('heroKind'));
    // The copy (from airplay-copy, approved by Parker 2026-10-16), exactly as written: two headed
    // blocks. "considered*" keeps its asterisk with no footnote, on purpose.
    const what = document.createElement('section');
    what.className = 'yours'; what.id = 'heroWhat';
    what.innerHTML = `<p><b>One knob. One speaker.</b> Hear the volume, see the knob, "reach out and touch me." It turns, it feels <em>considered*</em>, and the thing you expect changes.</p>`;
    document.getElementById('heroSub').replaceWith(what);
    document.getElementById('heroCtas').innerHTML = '<a class="btn" href="#plate" id="tryIt">Try the demo <span aria-hidden="true">↓</span></a>'
      + '<a class="link" href="#tabs" id="toHome">Use virtual panel with your real devices <span aria-hidden="true">→</span></a>';
    document.getElementById('tryIt').addEventListener('click', e => {
      e.preventDefault();
      showTab('Aptik'); placeQrHint();          // the panel's own tab, in case another one is open
      // the QR hint (or, once set up, the panel) just under the header, the panel below it
      const header = document.querySelector('.site-header'), hint = document.getElementById('qrHint');
      const target = hint && !hint.hidden ? hint : document.getElementById('plate');
      const top = target.getBoundingClientRect().top + scrollY - (header ? header.offsetHeight : 0) - 24;
      scrollTo({ top, behavior: 'smooth' });
    });

    // "Run at home": its own tab, the last one
    const tab = document.createElement('button');
    Object.assign(tab, { id: 'tabHome', textContent: 'Run at home' });
    tab.setAttribute('role', 'tab'); tab.setAttribute('aria-controls', 'paneHome'); tab.dataset.tab = 'Home';
    document.getElementById('tabsAbout').appendChild(tab);   // with what Aptik is, below the demo's tabs
    tab.addEventListener('click', () => showTab('Home'));
    const sec = document.createElement('section');
    sec.className = 'pane'; sec.id = 'paneHome'; sec.hidden = true;
    sec.setAttribute('role', 'tabpanel'); sec.setAttribute('aria-labelledby', 'tabHome');
    sec.innerHTML = `<div class="athome" id="athome">
      <h3>Run it on your home network</h3>
      <p>Have HomePod, Sonos or Syng speakers? Download the same software and run it on a computer on your Wi-Fi.
         It finds your real speakers, you set them up from the same screen, and the demo devices are still there if you want them.
         It's open source and MIT licensed.</p>
      <h4>Ask your AI to set it up</h4>
      <p>Paste this into Claude Code or another coding agent on that computer. It reads the instructions in the repo, explains what it will do, and waits for your OK.</p>
      <pre id="agentPrompt"></pre>
      <div class="row"><button class="text" id="copyPrompt">Copy</button><span class="done" id="copied" hidden>Copied</span></div>
      <h4>Or do it yourself</h4>
      <p>On a Mac or Linux computer with <a href="https://docs.astral.sh/uv/" target="_blank" rel="noopener">uv</a> (on a Mac: <code>brew install uv</code>; uv fetches Python itself):</p>
      <pre>git clone https://github.com/wipcomputer/wip-aptik-model-01
cd wip-aptik-model-01
./run.sh</pre>
      <p style="margin-top:14px">Then open http://127.0.0.1:8080/local.</p>
      <p>Everything is on <a href="https://github.com/wipcomputer/wip-aptik-model-01" target="_blank" rel="noopener">GitHub</a>.</p>
    </div>`;
    document.getElementById('paneHelp').after(sec);

    // "Make it yours": right after the opening paragraphs
    const yours = document.createElement('section');
    yours.className = 'yours'; yours.id = 'yours';
    yours.innerHTML = `<p><b>Make it yours.</b> Every design file and line of code is open. Have a CNC shop mill you a titanium faceplate and matching knob. Ask your AI to change the font or add a new device we haven't thought of. Use it, change it, share it.</p>
      <p>The Work In Progress Computer ecosystem is open source… and easy to make yours.</p>`;
    what.after(yours);                                     // in the copy's order: after "One knob. One speaker."
    document.getElementById('agentPrompt').textContent = PROMPT;
    document.getElementById('toHome').addEventListener('click', e => {
      e.preventDefault();
      showTab('Home');
      document.getElementById('tabsAbout').scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
    document.getElementById('copyPrompt').addEventListener('click', async () => {
      try { await navigator.clipboard.writeText(PROMPT); }
      catch {   // no clipboard access: select it so the visitor can copy it themselves
        const r = document.createRange(); r.selectNodeContents(document.getElementById('agentPrompt'));
        getSelection().removeAllRanges(); getSelection().addRange(r);
        return;
      }
      const done = document.getElementById('copied');
      done.hidden = false; setTimeout(() => { done.hidden = true; }, 2000);
    });
  });
})();

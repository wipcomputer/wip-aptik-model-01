// Unit tests for the panel's rules (wallvol/web/panel-logic.js), from the
// shared cases in tests/vectors/panel_logic.json (the firmware's C port runs
// the same cases). Fast: no browser, no server.
//
//   node tests/panel_logic_test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';

const require = createRequire(import.meta.url);
const L = require('../wallvol/web/panel-logic.js');
const { cases } = JSON.parse(readFileSync(new URL('./vectors/panel_logic.json', import.meta.url)));

for (const c of cases) {
  test(`${c.fn}: ${c.why}`, () => {
    assert.ok(typeof L[c.fn] === 'function', `panel-logic.js has no ${c.fn}()`);
    const got = L[c.fn](...c.args);
    if (c.expect !== null && typeof c.expect === 'object') {
      for (const [k, v] of Object.entries(c.expect)) assert.deepEqual(got[k], v, `${c.fn}(${JSON.stringify(c.args)}).${k}`);
    } else {
      assert.deepEqual(got, c.expect, `${c.fn}(${JSON.stringify(c.args)})`);
    }
  });
}

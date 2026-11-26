// Mechanism-round proposal operators (tools/polysim/mechanism.mjs) on deterministic fixtures.
import assert from "node:assert/strict";
import { test } from "node:test";
import { rng } from "../tools/polysim/edits.mjs";
import { COLORED_PARAMS, KEYMIX_PARAMS, PROPOSALS, SOLID_PARAMS, brownian, coloredWindow, proposalFor } from "../tools/polysim/mechanism.mjs";
import { pulseOp } from "../tools/polysim/pulse.mjs";
import { DOWN, LEFT, RIGHT, UP } from "../tools/polysim/transcript.mjs";

const lap = (n) => Uint8Array.from({ length: n }, (_, f) => UP | (f % 7 < 3 ? LEFT : f % 7 === 5 ? RIGHT : 0));

test("frozen parameters", () => {
  assert.equal(COLORED_PARAMS.sigma, 0.43);
  assert.deepEqual(COLORED_PARAMS.opProbs, { steer: 0.7, down: 0.15, up: 0.15 });
  assert.deepEqual(KEYMIX_PARAMS.key_probs, [[LEFT, 0.35], [RIGHT, 0.35], [DOWN, 0.15], [UP, 0.15]]);
  assert.equal(KEYMIX_PARAMS.no_remove_bits, UP);
  assert.equal(SOLID_PARAMS.solid, true);
  assert.deepEqual(PROPOSALS, ["pulse", "random", "colored", "keymix", "solid"]);
  assert.throws(() => proposalFor("nope"));
});

test("brownian noise is zero-mean, unit-variance and correlated", () => {
  const x = brownian(rng(3), 400);
  const mean = x.reduce((a, b) => a + b, 0) / x.length;
  const v = x.reduce((a, b) => a + (b - mean) ** 2, 0) / x.length;
  assert.ok(Math.abs(mean) < 1e-9 && Math.abs(v - 1) < 1e-9);
  let c = 0;
  for (let i = 1; i < x.length; i++) c += x[i] * x[i - 1];
  assert.ok(c / (x.length - 1) > 0.9, "lag-1 autocorrelation of a random walk is high");
});

test("every operator writes only inside the window and keeps keys valid", () => {
  for (const name of PROPOSALS) {
    const random = rng(11);
    for (let n = 0; n < 300; n++) {
      const base = lap(4000);
      const k = base.slice();
      proposalFor(name)(random, k, 1000, 2000);
      for (let f = 0; f < 4000; f++) if (f < 1000 || f >= 2000) assert.equal(k[f], base[f], `${name} wrote outside at ${f}`);
      for (let f = 1000; f < 2000; f++) assert.ok(!((k[f] & LEFT) && (k[f] & RIGHT)) || ((base[f] & LEFT) && (base[f] & RIGHT)) || name === "random" || name === "keymix", `${name} pressed both steering keys at ${f}`);
    }
  }
});

test("coloured noise changes frames and sigma 0 changes none", () => {
  const random = rng(5);
  const base = lap(3000);
  let changed = 0;
  for (let n = 0; n < 100; n++) {
    const k = base.slice();
    coloredWindow(random, k, 1000, 2000);
    for (let f = 1000; f < 2000; f++) changed += k[f] !== base[f];
    const z = base.slice();
    coloredWindow(random, z, 1000, 2000, { ...COLORED_PARAMS, sigma: 0 });
    assert.deepEqual(z, base);
  }
  assert.ok(changed > 0);
});

test("keymix never removes a held throttle run", () => {
  const random = rng(9);
  const held = new Uint8Array(3000).fill(UP);
  for (let n = 0; n < 500; n++) {
    const k = held.slice();
    const ops = proposalFor("keymix")(random, k, 1000, 2000);
    assert.ok(!ops.some((o) => o.startsWith(`remove:${UP}@`)), ops.join(" "));
  }
});

test("solid pulse writes one block per steer op (period = window)", () => {
  for (let s = 0; s < 200; s++) {
    const k = new Uint8Array(3000);
    const desc = pulseOp(rng(s), k, 1000, 2000, { ...SOLID_PARAMS, opProbs: { steer: 1 } });
    const [, a, len] = desc.match(/steer@(\d+)\+(\d+)/).map(Number);
    let runs = 0;
    for (let f = a; f < a + len; f++) if ((k[f] & (LEFT | RIGHT)) && (f === a || !(k[f - 1] & (LEFT | RIGHT)))) runs++;
    assert.ok(runs <= 1, desc);
  }
});

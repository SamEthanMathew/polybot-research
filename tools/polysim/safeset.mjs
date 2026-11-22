// S2: sampled safe set and terminal value for G1 (horizon-gated search programme; LMPC sampled safe set, arXiv 1610.06534,
// 1901.08184). Rows are (position, speed, heading, time-to-go) from finished laps known to the run: the base lap, every
// shared best lap, and every lap the worker itself finished. Never a lap from outside the run (the faster PolyTAS lap
// would leak the benchmark's answer).
//
// Time-to-go of trace index i is frames - (i + 1): referenceTrace stores the state after frame i + 1 at index i, so a car
// exactly on a stored lap at the same frame scores elapsed + time-to-go = that lap's finish frame.
//
// Lookups are pure arithmetic on stored rows and charge no simulator ticks.

import { stateHeading, statePosition, stateSpeed } from "./repair.mjs";

export const SAFESET_PARAMS = { radius: 2, headingTolDeg: 30 }; // frozen for S2 (dev round 3 won the freeze rule: +101 vs +97 ms summed; round 1: r 2, tol 20; round 2: r 4, tol 20)

const angleDiff = (a, b) => Math.abs(((a - b + 540) % 360) - 180);

export class SafeSet {
  constructor({ radius = SAFESET_PARAMS.radius, headingTolDeg = SAFESET_PARAMS.headingTolDeg } = {}) {
    this.radius = radius;
    this.headingTolDeg = headingTolDeg;
    this.cells = new Map();
    this.pos = [];
    this.speed = [];
    this.heading = [];
    this.ttg = [];
    this.laps = new Set();
  }

  get size() { return this.ttg.length; }

  key(x, y, z) { return `${Math.floor(x / this.radius)},${Math.floor(y / this.radius)},${Math.floor(z / this.radius)}`; }

  /** Add every row of a finished lap trace ({ frames, pos, speed, heading }). A lap with the same id is added once. */
  addLap(trace, id = null) {
    if (id !== null) {
      if (this.laps.has(id)) return false;
      this.laps.add(id);
    }
    for (let i = 0; i < trace.frames; i++) {
      const x = trace.pos[3 * i], y = trace.pos[3 * i + 1], z = trace.pos[3 * i + 2];
      const row = this.ttg.length;
      this.pos.push(x, y, z);
      this.speed.push(trace.speed[i]);
      this.heading.push(trace.heading[i]);
      this.ttg.push(trace.frames - (i + 1));
      const k = this.key(x, y, z);
      const cell = this.cells.get(k);
      if (cell) cell.push(row); else this.cells.set(k, [row]);
    }
    return true;
  }

  /** Nearest row within `radius` metres whose heading is within `headingTolDeg`; ties go to the smaller time-to-go. */
  nearest(p, headingDeg) {
    const r2 = this.radius * this.radius;
    const cx = Math.floor(p[0] / this.radius), cy = Math.floor(p[1] / this.radius), cz = Math.floor(p[2] / this.radius);
    let best = -1, bestD = Infinity;
    for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) for (let dz = -1; dz <= 1; dz++) {
      const cell = this.cells.get(`${cx + dx},${cy + dy},${cz + dz}`);
      if (!cell) continue;
      for (const row of cell) {
        const ex = this.pos[3 * row] - p[0], ey = this.pos[3 * row + 1] - p[1], ez = this.pos[3 * row + 2] - p[2];
        const d = ex * ex + ey * ey + ez * ez;
        if (d > r2 || angleDiff(this.heading[row], headingDeg) > this.headingTolDeg) continue;
        if (d < bestD || (d === bestD && this.ttg[row] < this.ttg[best])) { best = row; bestD = d; }
      }
    }
    return best < 0 ? null : { row: best, dist: Math.sqrt(bestD), ttg: this.ttg[best], speed: this.speed[best] };
  }
}

/**
 * Safe-set end score on the projected-finish scale (ms): elapsed + time-to-go of the nearest safe-set row + speed deficit
 * penalty against that row. Fallback when no row is in range: the current end score (`fallback(car)`, M1's lag-behind-ref
 * score) shifted onto the same scale by ref.frames + 1, so fallback candidates rank among themselves exactly as before.
 * Finished candidates: frames - 1e6 (M1's finished score, same shift).
 */
export function safeSetScore(car, ref, end, opts, p, safe, fallback) {
  if (car.hasFinished) return car.frames - 1e6;
  if (!car.state || car.frames < end) return Infinity;
  statePosition(car.state, p);
  const hit = safe.nearest(p, stateHeading(car.state));
  if (!hit) return fallback(car) + ref.frames + 1;
  return car.frames + hit.ttg + opts.speedPenaltyMs * Math.max(0, hit.speed - stateSpeed(car.state));
}


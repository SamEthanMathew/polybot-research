// Component B line archive (docs/research/component-b.md): cells are (section, line family); each cell keeps the lap
// with the lowest time through its section and the next one. A lap's overall time does not matter, so slow laps can
// be elites. Pure arithmetic: no simulator, no randomness of its own.

/** Port of polybot.research.lines.project: progress (monotone) and signed lateral offset of a position track. */
export function projectLap(families, pos, frames, back = 5, ahead = 40) {
  const { points, tangent, left } = families.reference;
  const { s: refS, spacing } = families;
  const m = refS.length;
  const loOff = Math.trunc(back / spacing), hiOff = Math.trunc(ahead / spacing);
  const s = new Float64Array(frames), d = new Float64Array(frames);
  let current = 0, top = -Infinity;
  for (let i = 0; i < frames; i++) {
    const x = pos[3 * i], y = pos[3 * i + 1], z = pos[3 * i + 2];
    const lo = Math.max(0, current - loOff), hi = Math.min(m, current + hiOff + 1);
    let best = Infinity, index = lo;
    for (let j = lo; j < hi; j++) {
      const dx = points[3 * j] - x, dy = points[3 * j + 1] - y, dz = points[3 * j + 2] - z;
      const q = dx * dx + dy * dy + dz * dz;
      if (q < best) { best = q; index = j; }
    }
    current = index;
    const ox = x - points[3 * index], oy = y - points[3 * index + 1], oz = z - points[3 * index + 2];
    top = Math.max(top, refS[index] + ox * tangent[3 * index] + oy * tangent[3 * index + 1] + oz * tangent[3 * index + 2]);
    s[i] = top;
    d[i] = ox * left[3 * index] + oy * left[3 * index + 1] + oz * left[3 * index + 2];
  }
  return { s, d };
}

/** Each section's per-bin offset from the human median, as Phase 1 clustered it. Empty or unknown bins are zero. */
export function sectionProfiles(families, s, d) {
  const sums = new Float64Array(families.bins), counts = new Float64Array(families.bins);
  for (let i = 0; i < s.length; i++) {
    const b = Math.floor(s[i] / families.bin_m);
    if (b >= 0 && b < families.bins) { sums[b] += d[i]; counts[b] += 1; }
  }
  return families.sections.map(({ lo, hi, median_d: median }) => {
    const profile = new Float64Array(hi - lo);
    for (let b = lo; b < hi; b++) {
      if (counts[b] > 0 && median[b - lo] !== null) profile[b - lo] = sums[b] / counts[b] - median[b - lo];
    }
    return profile;
  });
}

/** Index of the nearest centroid (Euclidean, as k-means assigns); a tie goes to the lower index. */
export function nearestFamily(profile, centroids) {
  let best = 0, bestD = Infinity;
  centroids.forEach((centroid, c) => {
    let q = 0;
    for (let i = 0; i < profile.length; i++) q += (profile[i] - centroid[i]) ** 2;
    if (q < bestD) { bestD = q; best = c; }
  });
  return best;
}

/** Family index per section for a traced lap (``referenceTrace`` output). */
export function labelLap(families, trace) {
  const { s, d } = projectLap(families, trace.pos, trace.frames);
  return sectionProfiles(families, s, d).map((profile, k) => nearestFamily(profile, families.sections[k].centroids));
}

/** Section times (ms) from checkpoint crossings. */
export function sectionTimes(trace, sections) {
  const bounds = [0, ...trace.crossings.filter((c) => c < trace.frames), trace.frames];
  if (bounds.length !== sections + 1) throw new Error(`${bounds.length - 1} sections, expected ${sections}`);
  return bounds.slice(1).map((b, i) => b - bounds[i]);
}

export const cellKey = (section, family) => `${section}:${family}`;

/** Elite score of 0-based section ``k``: its time plus the next section's, so a bad exit does not pay. */
export function eliteScore(splits, k) {
  return splits[k] + (splits[k + 1] ?? 0);
}

export function createArchive(families) {
  return { sections: families.sections.map((s) => s.centroids.length), cells: new Map() };
}

/** Offer a lap ({id, labels, splits, ...}) to its cells. A tie keeps the older elite. Returns the elites inserted. */
export function offerLap(archive, lap, extra = {}) {
  const inserted = [];
  lap.labels.forEach((family, k) => {
    const key = cellKey(k + 1, family);
    const score = eliteScore(lap.splits, k);
    const held = archive.cells.get(key);
    if (held && held.score <= score) return;
    const elite = { ...lap, ...extra, key, section: k + 1, family, score };
    archive.cells.set(key, elite);
    inserted.push(elite);
  });
  return inserted;
}

/** A switch target: a section uniform among those with an occupied alternative, then a cell uniform among them. */
export function chooseSwitch(archive, labels, random) {
  const options = [];
  archive.sections.forEach((count, k) => {
    const cells = [];
    for (let f = 0; f < count; f++) {
      const elite = archive.cells.get(cellKey(k + 1, f));
      if (f !== labels[k] && elite) cells.push(elite);
    }
    if (cells.length) options.push(cells);
  });
  if (!options.length) return null;
  const cells = options[Math.floor(random() * options.length)];
  return cells[Math.floor(random() * cells.length)];
}

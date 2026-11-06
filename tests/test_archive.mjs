// Line archive on a straight synthetic reference (deterministic, no game files).
import test from "node:test";
import assert from "node:assert/strict";
import { cellKey, chooseSwitch, createArchive, eliteScore, labelLap, nearestFamily, offerLap, projectLap, sectionProfiles,
  sectionTimes } from "../tools/polysim/archive.mjs";

// Reference along +x, 0.5 m spacing, 100 m long; left of +x is -z in the project's y-up cross product (up x tangent).
const m = 201;
const families = {
  bin_m: 5, spacing: 0.5, bins: 19, s: Array.from({ length: m }, (_, i) => i * 0.5),
  reference: {
    points: Array.from({ length: m }, (_, i) => [i * 0.5, 0, 0]).flat(),
    tangent: Array.from({ length: m }, () => [1, 0, 0]).flat(),
    left: Array.from({ length: m }, () => [0, 0, -1]).flat(),
  },
  sections: [
    { section: 1, lo: 0, hi: 10, centroids: [new Array(10).fill(0)], median_d: new Array(10).fill(0) },
    { section: 2, lo: 10, hi: 19, centroids: [new Array(9).fill(-1), new Array(9).fill(1)], median_d: new Array(9).fill(0) },
  ],
};

function lapAlong(offsetAt) {
  const frames = 96;
  const pos = new Float64Array(frames * 3);
  for (let i = 0; i < frames; i++) pos.set([i, 0, -offsetAt(i)], 3 * i);
  return { pos, frames, crossings: [50] };
}

test("projection gives progress and signed left offset", () => {
  const { s, d } = projectLap(families, lapAlong(() => 2).pos, 96);
  assert.equal(s[10], 10);
  assert.equal(d[10], 2);
});

test("progress is monotone when the car moves back", () => {
  const pos = Float64Array.from([10, 0, 0, 9, 0, 0, 11, 0, 0]);
  assert.deepEqual(Array.from(projectLap(families, pos, 3).s), [10, 10, 11]);
});

test("a window stops the projection jumping far ahead along the reference", () => {
  const pos = Float64Array.from([0, 0, 0, 90, 0, 0]);
  assert.equal(projectLap(families, pos, 2).s[1], 90); // tangent progress still measured, from the window's last sample
  assert.equal(projectLap(families, pos, 2, 5, 40).d[1], 0);
});

test("section profiles subtract the human median and treat empty bins as zero", () => {
  const s = Float64Array.from([52, 57]);
  const d = Float64Array.from([3, 5]);
  const shifted = { ...families, sections: [{ ...families.sections[1], median_d: [1, null, ...new Array(7).fill(0)] }] };
  assert.deepEqual(Array.from(sectionProfiles(shifted, s, d)[0]), [2, 0, 0, 0, 0, 0, 0, 0, 0]);
});

test("the nearest centroid uses the whole profile, not its mean; ties go to the lower index", () => {
  const centroids = [[1, -1], [-1, 1]]; // equal means, different shapes
  assert.equal(nearestFamily([0.5, -0.5], centroids), 0);
  assert.equal(nearestFamily([-0.5, 0.5], centroids), 1);
  assert.equal(nearestFamily([0, 0], centroids), 0);
});

test("labels follow the side of the reference", () => {
  assert.deepEqual(labelLap(families, lapAlong((i) => (i < 50 ? 0 : 1))), [0, 1]);
  assert.deepEqual(labelLap(families, lapAlong((i) => (i < 50 ? 0 : -1))), [0, 0]);
});

test("section times ignore a crossing recorded at the finish frame and reject a missing section", () => {
  assert.deepEqual(sectionTimes({ crossings: [40, 90, 100], frames: 100 }, 3), [40, 50, 10]);
  assert.throws(() => sectionTimes({ crossings: [40], frames: 100 }, 3));
});

test("elite score covers the section and the next one, and the last section alone", () => {
  assert.equal(eliteScore([1, 2, 4], 0), 3);
  assert.equal(eliteScore([1, 2, 4], 2), 4);
});

test("a lap slow overall takes a cell when its section pair is fastest; a tie keeps the elite", () => {
  const archive = createArchive(families);
  offerLap(archive, { id: "a", frames: 100, labels: [0, 0], splits: [50, 50] });
  const slow = offerLap(archive, { id: "b", frames: 900, labels: [0, 1], splits: [40, 860] });
  assert.deepEqual(slow.map((e) => e.key), ["2:1"]); // section 1 score 900 loses; empty cell 2:1 is taken
  const fast = offerLap(archive, { id: "c", frames: 950, labels: [0, 0], splits: [920, 30] });
  assert.deepEqual(fast.map((e) => e.id), ["c"]);
  assert.equal(archive.cells.get("2:0").id, "c");
  assert.equal(archive.cells.get("1:0").id, "a");
  assert.equal(offerLap(archive, { id: "d", frames: 950, labels: [0, 0], splits: [920, 30] }).length, 0);
});

test("a switch picks only occupied cells the incumbent does not use, or none", () => {
  const archive = createArchive(families);
  offerLap(archive, { id: "a", frames: 100, labels: [0, 0], splits: [50, 50] });
  assert.equal(chooseSwitch(archive, [0, 0], () => 0), null);
  offerLap(archive, { id: "b", frames: 100, labels: [0, 1], splits: [50, 50] });
  assert.equal(chooseSwitch(archive, [0, 0], () => 0.99).key, cellKey(2, 1));
  assert.equal(chooseSwitch(archive, [0, 1], () => 0.5).key, cellKey(2, 0));
});

test("provenance is kept on the elite", () => {
  const archive = createArchive(families);
  const [elite] = offerLap(archive, { id: "a", parent: "p", source: "search", frames: 100, labels: [0, 0], splits: [50, 50] }, { tick: 7 });
  assert.deepEqual([elite.id, elite.parent, elite.source, elite.frames, elite.tick], ["a", "p", "search", 100, 7]);
});

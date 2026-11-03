// Export top PolyTrack leaderboard entries and their input recordings.
//
// The leaderboard API only answers requests from the game's own page, so run
// this in the browser devtools console while https://app-polytrack.kodub.com/0.6.3/
// is open. It performs the same read-only GET requests the game makes when the
// leaderboard is viewed and a ghost is loaded, paced slowly, then downloads a
// JSON file. Convert it with `python -m polybot.leaderboard convert <file>`.
//
// Edit the constants below to choose another track or depth.

(async () => {
  const TRACK_NAME = "Summer 5";
  const TRACK_ID = "7603aaeffa1989a649dfaa8e1804bed4481b49df233e377687d0669899566e52";
  const VERSION = "0.6.3";
  const TOP_N = 50;
  const ONLY_VERIFIED = true;
  const PAGE_SIZE = 25;
  const RECORDING_BATCH = 10;
  const DELAY_MS = 750;

  const api = "https://vps.kodub.com/v6/";
  const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  const getJson = async (path, params) => {
    const response = await fetch(`${api}${path}?${new URLSearchParams(params)}`);
    if (!response.ok) throw new Error(`${path} returned HTTP ${response.status}`);
    return response.json();
  };

  const entries = [];
  let total = null;
  for (let skip = 0; skip < TOP_N; skip += PAGE_SIZE) {
    const page = await getJson("leaderboard", {
      version: VERSION, trackId: TRACK_ID, skip: String(skip),
      amount: String(Math.min(PAGE_SIZE, TOP_N - skip)), onlyVerified: String(ONLY_VERIFIED),
    });
    total = page.total;
    page.entries.forEach((entry, index) => entries.push({ ...entry, position: skip + index + 1 }));
    if (page.entries.length === 0) break;
    await sleep(DELAY_MS);
  }

  for (let start = 0; start < entries.length; start += RECORDING_BATCH) {
    const batch = entries.slice(start, start + RECORDING_BATCH);
    const recordings = await getJson("recordings", {
      version: VERSION, ids: batch.map((entry) => entry.id).join(","),
    });
    batch.forEach((entry, index) => {
      const item = recordings[index];
      entry.recording = item?.recording ?? null;
      entry.recording_verified_state = item?.verifiedState ?? null;
    });
    console.log(`[PolyBot export] recordings ${start + batch.length}/${entries.length}`);
    await sleep(DELAY_MS);
  }

  const result = {
    schema: "polybot.leaderboard-export.v1",
    exported_at: new Date().toISOString(),
    game_version: VERSION,
    track_name: TRACK_NAME,
    track_id: TRACK_ID,
    only_verified: ONLY_VERIFIED,
    leaderboard_total: total,
    entries,
  };
  const slug = TRACK_NAME.toLowerCase().replace(/[^a-z0-9]+/g, "-");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([JSON.stringify(result, null, 2)], { type: "application/json" }));
  link.download = `${slug}-top${entries.length}.json`;
  link.click();
  const best = entries[0];
  console.log(`[PolyBot export] ${entries.length} entries; best ${best?.nickname} ${(best?.frames / 1000).toFixed(3)} s`);
})();

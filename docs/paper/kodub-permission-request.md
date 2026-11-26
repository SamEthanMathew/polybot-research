# Draft: permission request to Kodub (PolyTrack developer)

Status: DRAFT, 2026-11-26. Not sent. The user's own agent sends it, from the user's account; fill in the bracketed fields.
Why: CLAUDE.md §6 requires the developer's permission before submitting the paper or releasing any benchmark.
Every direction critique (docs/research/critique-2026-11-26.md) marks this as the critical path.

---

**Subject:** Research paper using PolyTrack: asking for your permission

Hi Kodub,

I'm [name], [role/affiliation]. I've been running a research project on PolyTrack and would like your permission before
I publish anything about it.

**What I built.** A headless, offline replay of PolyTrack 0.6.3 physics, built on the game's own released files. I
downloaded them from your site into a private local cache and have not modified or redistributed them. It reproduces
recorded laps to the exact frame. I use it to study search algorithms that improve lap inputs. The research question is
about optimisation in an exact, chaotic physics simulator: open-loop input edits early in a lap almost never survive to
the finish, and we measure where search starts to work.

**What I have not done.**
- I have never submitted anything to the leaderboard, profile or verification APIs. My tools block those calls.
- My leaderboard reads were read-only, rate-limited and made from the game's own page.
- No game code, WASM, tracks or assets are in my repository or anywhere public.
- Player nicknames are anonymised in everything I write.
- I don't claim world records. The public polytrack-tas board, which I credit, is faster than my laps.

**What I'd like your permission for.**
1. Publishing a paper (target: [venue, e.g. IEEE Conference on Games]) that names PolyTrack and describes the replay, the
   method and the results.
2. Optionally, releasing the research code: the search tools and analysis, **without** any game files. Users would
   download the game files from your site themselves. I could also release the input recordings used as starting laps
   (from the MIT-licensed polytrack-tas repository).
3. Anything you would rather I left out, for example details of the physics or of verification.

I'm happy to send you the draft before submission, to credit you however you like, or to change or drop anything you're
not comfortable with. If you'd rather I didn't publish at all, I'll respect that.

Thanks for making the game.

[name]
[contact]

---

Notes for the sender:
- Do not attach game files, recordings of other players, or the repository.
- Record the reply (date and summary) in docs/research/log.md and runs/research/summer-5/orchestrator/NEEDS_USER.md.
  Submission and any benchmark release stay blocked until permission arrives.

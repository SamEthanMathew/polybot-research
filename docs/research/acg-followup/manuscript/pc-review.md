# Independent skeptical conference-style review

**Manuscript reviewed:** `build/paper.pdf`, SHA-256 `ff64f5dc9d194025ef8610c85c8c022e7e2530da3466d8b04b0f9c4d227d6bf4`; review dated 27 December 2026. This is an internal independent critique, not an ACG program committee decision. Later changes require another review of the final PDF.

## Overall judgment

The paper is clearly relevant to Advances in Computer Games: it studies search, planning and control in a video game. Its strongest contribution is a controlled empirical investigation of reciprocal replay and repair of selected successful continuations, with useful negative and sensitivity results. Its significance is **specific and moderate**: one offline game implementation, one reference-following search and a small number of opening states. It does not show a general rule for deciding when to reuse a plan, an effective new controller, or improved performance against an incumbent-preserving policy. The numerical evidence is interesting enough for a conference submission, but a skeptical reviewer could reasonably regard generality and practical consequence as insufficient. Neither this review nor internal AI reviews establish acceptance odds, conference endorsement, or prize quality.

The [official ACG 2027 call](https://easychair.org/cfp/acg2027) explicitly covers video games, game AI and search, and scientific contributions produced by studying games. It requests an identified, single-blind English LNCS PDF of at most 12 pages including references, due 15 January 2027 at 23:59 AoE. The inspected identified PDF is 12 pages and contains the references, three main figures and five tables. This checks basic fit and page count, not final submission eligibility or all visual and bibliographic details. ACG has published work on [similar actions in nearby curling states](https://doi.org/10.1007/978-3-319-71649-7_13) and [evolutionary game-tree search](https://dblp.org/rec/conf/acg/NellerHC25.html); these illustrate topical fit, not a numerical acceptance threshold or evidence that this paper has equivalent impact.

## Novelty in context

The paper should not claim to be first to observe that executing a previously successful action sequence after a state perturbation can fail, that replay and replanning can differ, or that planning should preserve useful prior work. Those ideas have close precedents:

- [Gaina et al.](https://rdgain.github.io/assets/pdf/papers/gaina2020rhea.pdf) discuss rolling-horizon shift buffers and the possible retention of only plans consistent with an executed action. That is a population-search context, not this exact reciprocal intervention.
- [Goyal](https://arxiv.org/abs/2610.01626) measures action-error propagation under open-loop replay and closed-loop replanning across manipulation tasks; it is not a racing-game transfer experiment.
- [Ren et al.](https://arxiv.org/html/2610.02339v2) compare recorded-action replay from imperfect bridge landings with policy continuation and corresponding controls; their goal is robot-data stitching, not reciprocal game-control exchange.
- The Trackmania [handover study](https://github.com/vjeux/trackmania-tas/blob/ee7de0255fad0f349d94c25d1a36f121c7c02f7b/296482-scorpion-loop/README.md) documents failed equal-tick transfers, and its [repair study](https://github.com/vjeux/trackmania-tas/blob/e349e8498ec44fbeb256897e00ecf99449473035/267460-impossible-mini-trial-2/ENDING.md) describes local search repairing a failed run after fixed controls. These are technical project reports, not independent confirmation of this paper's protocols.
- [Jia et al.](https://arxiv.org/abs/2611.25347) distinguish failures of search and scoring and evaluate ways of reusing demonstrations in other model-based settings. Their setting differs, but it further weakens any broad claim to invent that diagnostic distinction.

The narrow defensible distinction is the specific reciprocal pairing of two verified PolyTrack continuations, equal-duration own-versus-borrowed playback and subsequent matched-stream one-pass search, together with recorded failure stages and deadline sensitivity. This is a methodological combination and case study, not proof that no similar experiment exists. The related-work section already cites much of this literature; its comparison would be sharper if it stated this distinction explicitly without implying that these prior approaches solve the identical task.

## Major scientific concerns

1. **The effective evidence base is much smaller than 244 independent situations.** The recovery panel selects 122 of 200 pairs because both initial searches finished; the two directions share each pair, and only seven Standard prefixes are distinct. In 119 pairs the opening cut occurs at one second. The bootstrap resamples 40 seed–worker labels and is explicitly conditional on this selected panel; its 95% interval is not an uncertainty statement over new games, tracks, sources or planners. Existing track and prefix reweighting are sensitivity analyses, not replacement independent units. A genuinely prospective panel with separately obtained sources and layouts would be the strongest extension.
2. **The measured contrast is not the isolated effect of duration.** Comparing the three- and eight-second protocols also changes road location, remaining time, inputs and states. The manuscript now acknowledges this in both abstract and body. Preserve that qualification wherever quoting the 50.4-point difference. The chosen $T+300$ ms final limit remains tight; a nonfinish is not proof of crashing or physical irrecoverability. The no-intermediate-cutoff rerun retains the final cap, so it establishes only that the planner could act without improving outcomes under that cap.
3. **Reference choice and playback source are entangled.** Standard windows mostly reproduce the starting-lap reference; Once windows do not. The reference-following recovery search can therefore favor one source for reasons not isolated by the own-versus-borrowed comparison. The same-donor re-pairing provides a useful different contrast, but does not randomize or cross reference source and playback source. Any broad mechanism claim about open-loop duration or proximity should remain conditional on this setup.
4. **There is no tested practical reuse decision.** The original own continuation is already known to finish all 244 cases. Replanning after own playback is an informative intervention but is not a stronger baseline than retaining the verified incumbent. Partner editing has mixed outcomes and assumes a donor is available. The follow-up gate prototype is not a publication-quality algorithm evaluation: its first small pilot had no incumbent fallback, all gates rejected, and the successor still has unresolved data, provenance and end-to-end accounting requirements. Do not present engineering smoke tests as evidence of a faster or more reliable controller.
5. **The proximity sensitivity is descriptive, not a state-equivalence or mechanism test.** The 0.25 m/5-degree threshold and outcomes were already inspected; its 129 directed comparisons come from 69 pairs, with 111 from two tracks. The wheel flags omit forces, the signed engine speed field is not a complete physical state, and differencing float32 positions over 10 ms is not instantaneous velocity. These measurements do not identify why outcomes changed. The revised wording correctly notes incomplete state and dependence; preserve it and do not present the nested threshold as new independent evidence.
6. **Checkpoint semantics and physics provenance limit interpretation.** The implementation checks the next still-unpassed checkpoint after a step, while replaying a selected commitment does not use that cutoff. The retrospective successful-output checks show no strict deadline violations in the recorded successes, but do not cover rejected candidate rollouts or failed runs; they do not prove a strict-boundary counterfactual would select the same actions. The two JavaScript runtimes share game logic, so their agreement is useful replay validation, not independent implementation of the physics.
7. **The secondary score comparison is fragile and partly orthogonal.** The paper responsibly reports the 187-versus-360 adverse development finishes, the sign-symmetry assumption and the sensitivity of the $p=.03125$ result to dropping a positive track. Related track families and one influential track limit population interpretation. The reference-score and continuation-reuse questions make for two competing stories; if space is needed, give the reciprocal intervention and its limitations priority over extra score-study detail, without dropping adverse findings.

## The new one-pair pilot

The [complete adaptive pilot](../independent/recovery-report.md) attempted two source pairs, found one eligible pair on a previously used Winter 1 layout and source, and ran all eight prescribed cells. It reports own-versus-borrowed finishes of 2/2 versus 1/2 at three seconds and 2/2 versus 0/2 at eight seconds. Its two directions share a pair, reference and stream; one earlier pair was ineligible. The result is genuinely useful feasibility and negative-outcome documentation, but a single adaptively selected pair cannot establish generalization, independence or a population effect.

**Recommendation:** keep the full pilot, selection flow, costs, strict replay checks and all eight outcomes in the follow-up report and reduced supplement rather than using scarce main-paper space as though this were a confirmation study. If the author elects to mention it in the paper, state both attempted/eligible pair counts, previously used source/layout, all paired outcomes, and its exploratory nature. Do not report only the favorable eight-second contrast or call the track untouched by the project.

## The finish-allowance pilot

The independently reviewed [16-cell allowance pilot](../slack/report.md) is more directly relevant to a central weakness of the paper: all 146 no-action recoveries still failed under $T+300$ ms even after intermediate cutoffs were removed. Among two previously studied, selected eight-second exchanged-playback cases, the Desert 1 case failed under $T+300$ ms at both widths but finished under $T+2$ s at $T+309$ and $T+306$ ms; the Winter 5 case failed at both allowances and widths. The longer allowance also changes the rollout horizon and action selections, so these are different search protocols rather than continuations of identical short-cap trajectories. This is not a causal estimate of the effect of extra time alone, evidence of width-four superiority, or independent population confirmation.

**Recommendation:** a compact, explicitly exploratory statement of the two-case result in the main deadline-sensitivity discussion would improve calibration, because it shows an actual case where a changed allowance/search protocol does finish. Give both cases, both widths, the 306/309 ms finish offsets and the horizon-change caveat. The 16-cell table, own controls, step-accounting boundaries, same-engine independent replay audit and missing software-seal items belong in the supplement. The numerical distribution must include or directly link to the reduced pilot ledger and verification material before the main paper relies on this new result. Do not describe the work as total-compute matched; the verifier and other work remain outside the tick cap.

## Publication readiness and concrete priorities

1. Keep the revised method, duration caveat and full adverse development counts. In the method's cost definition, consider calling $v$ the **engine's signed speed field in m/s** rather than implying a nonnegative speed magnitude; the new handoff audit observed negative values in three of the full 244 cases. The cut-state numbers themselves require the same precise interpretation.
2. Check all final references against their original sources and verify the final author, affiliation, abstract, figure descriptions and declarations. The recent arXiv papers cited above exist and are topically relevant; this is not an exhaustive bibliographic or numerical source audit.
3. The current manuscript says to contact the author for measurements. Before submission, prepare an accessible, stable version of the permitted reduced original archive **and** follow-up numerical supplement with matching scripts, clear run commands and hashes. The reduced files support arithmetic reproduction, not independent simulator reruns. State explicitly that the game and recordings require separately obtained access; Kodub's research permission does not itself confer redistribution rights. No automated result should be uploaded to a leaderboard. A public archive is a strong reproducibility improvement, not an express requirement identified in the conference call.
4. The paper declares substantial Codex use and the author's responsibility. Sam must independently understand the methods, verify citations and evidence, make substantive scholarly judgments and approve the actual declarations and final PDF; an AI review cannot supply that human oversight. Confirm originality and no simultaneous submission as required by the call.
5. After all pending fixed-schedule experiments and independent reviews are complete, decide whether their results actually improve the argument. Preserve null and excluded cases. Rebuild the exact source, final PDF and numerical packages together, recheck 12 pages and text/figures, and compare the packages against the final claims. Do not advertise a pilot as matched-total-compute or a new source as held out from the entire project if those statements are not supported.

The inspected draft is a plausible empirical submission after those checks. Its present evidential limitations remain substantive even if formatting and arithmetic are correct; improved transparency cannot by itself turn one selected game case study into a demonstrated general-purpose method.

## Updated manuscript re-review — 27 December 2026

I re-reviewed the updated PDF, SHA-256
`ba707248e264180d661e10addc93c0852ccfb24ac7a39aa3a55d852bf6421734`.
It is 12 pages including references; its final build log contains no
unresolved-reference, overfull-box or other LaTeX warnings. The
identified authorship and LNCS presentation remain appropriate for the
[ACG call](https://easychair.org/cfp/acg2027). The scientific assessment
above remains: clearly relevant and a defensible controlled case study,
with limited independent coverage and no demonstrated practical gate.

I independently read the complete reduced 16-cell allowance ledger and
confirmed the manuscript's reported exchanged-playback outcomes: Desert 1
failed under $T+300$ ms for widths 1 and 4 and finished at $T+309$ and
$T+306$ ms, respectively, under $T+2$ s; Winter 5 failed under both caps
and widths. The text accurately says these are two selected receivers, the
longer cap changes search horizons and choices, the pilot's seal omitted a
Python dependency and runtime hashes, and verification was outside the
16-million-tick budget. The study retained mandatory game checkpoints,
removed intermediate time cutoffs, and replays used the same game engine.
The new paragraph is an appropriately qualified improvement: it documents
a concrete changed-protocol finish without claiming general recovery or an
isolated effect of finish time.

The new method text describes the signed engine speed field and preserves
the checkpoint and causal-duration qualifications. The secondary score
study still reports its unfavorable 187/400 versus 360/400 development
finishes as well as the fragility of its track-level test. The new tight
proximity description remains post hoc and distinguishes incomplete state
from a physical explanation. The old two-pair adaptive source experiment
remains supplementary; this is appropriate given its one eligible pair.

Remaining prioritized improvements:

1. **Method clarity:** the new paragraph calls the recovery methods beam
   widths 1 and 4 without defining the width-four construction. If space
   permits, note that width four divides 128 edits among up to four
   surviving parents and adds an aligned candidate per parent. This is a
   different search policy, not a guaranteed stronger or proposal-matched
   version of width one. Identify the two receivers as drawn from the
   earlier selected panel. These are readability and reproducibility
   qualifications, not errors in the reported result.
2. **Terminology consistency:** the opening-exchange paragraph still calls
   the same decoded field simply “speed.” The method and new handoff
   paragraph correctly say “signed speed field.” Aligning the opening-cut
   wording avoids suggesting an independently established nonnegative
   speed magnitude.
3. **Reproducibility and author review:** the current paper still directs
   readers to contact the author. The local follow-up archive now contains
   the 16-cell reduced ledger, methods, audit and figure, and its numerical
   verifier reproduces the reduced summaries. Before submission, ensure a
   stable permitted access path for it and the original archive, and make
   explicit that the archives alone cannot recreate the private simulations.
   Sam must personally verify the claims, citations, AI and competing-interest
   declarations, and final identified PDF. These steps do not guarantee
   acceptance or generality.

Any source change after this snapshot requires a new PDF hash, clean build,
page and figure check, and coordinated regeneration of source and numerical
packages. The present review does not establish that every citation or every
raw simulation event was independently verified.

## Final-snapshot verification — 27 December 2026

I reviewed PDF SHA-256
`1b647f034890d63419ceff547b534c06c6710df567607867e1af25b7945e4e74`.
It is 12 pages including references, has the identified author and
affiliation required by the single-blind [ACG call](https://easychair.org/cfp/acg2027),
and its final LaTeX log has no unresolved-reference, overfull-box or other
LaTeX warnings. An isolated build of the matching source archive reproduced
the extracted PDF text and all 12 rasterized pages at 45 dpi. This is
rendered-content agreement, not a claim that the two PDF binaries have the
same hash.

The earlier two wording suggestions are resolved. The opening-cut and
method descriptions now name the engine's signed speed field, and the
allowance pilot identifies its two prior receivers and explains that width
four distributes 128 edits among up to four parents. The pilot paragraph
properly covers reference construction, playback and search under the
16-million-tick cap, excludes verification from that cap, reports both
cases and both widths, and says longer limits alter horizons and choices.
Its outcome counts match the complete reduced ledger and independent audit.
The AI declaration names the tool, dates and substantive assistance; its
accuracy and the competing-interest and other author declarations must be
confirmed by Sam. The reduced follow-up verifier passes for the state and
pilot ledgers, but does not recreate the private game simulation.

No further blocking wording or arithmetic issue was identified in this
snapshot. The substantive limitations in this review remain: selected and
dependent cases, one game and search method, reference/control confounding,
limited follow-up samples, and no validated incumbent-preserving practical
gate. Stable access to both permissible numerical archives, Sam's scientific
and citation review, and final portal/originality checks remain for
submission readiness. This internal review is not a program committee
decision, a guarantee of acceptance, or independent physics validation.

## Disclosure revision — 27 December 2026

The revised PDF has SHA-256
`b529b15d06299ae7afafcd7297bf943854c1197690025a1cf87c863c76a81a50`.
It remains 12 pages with no final LaTeX warnings. The Methods section
now says Codex assisted with study design and implementation,
simulations, analysis, and drafting text and figures; the more detailed
credits declaration identifies the tools, dates, literature review,
interpretation and manuscript work. Both statements appear in the PDF.
The author must confirm the disclosure and other declarations against
actual use and take responsibility for the scientific content.

At the time of this check, `paper-source.zip` still contained the prior
Methods text. Regenerate the source archive and repeat its isolated PDF
build and consistency checks before using it as the package for this
snapshot. The scientific and reproducibility limitations above are
unchanged; the disclosure change does not itself validate the underlying
results or confer conference approval.

**Resolution.** The rebuilt `paper-source.zip` has SHA-256
`f0d2ed0f909355c20703f9ac9897dc9ca9ffb92d981fd861464a5257225286f6`.
I checked that its Methods, credits, exchange and recovery sources match
the current files. The accompanying PDF retains SHA-256
`b529b15d06299ae7afafcd7297bf943854c1197690025a1cf87c863c76a81a50`.
The source-archive mismatch identified above is resolved; the isolated
rebuild is reported separately by the packaging check.

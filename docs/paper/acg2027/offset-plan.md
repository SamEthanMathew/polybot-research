# How much can one timing correction recover?

Written 17 December 2026, after the fixed and checkpoint-synchronised replacements but before evaluating the new offset set. The reviewer asked whether a better choice of timing at the join would change the finding. This exploratory sensitivity uses the same intervention, game, definitions and analysis population as the [replacement plan](suffix-plan.md).

## Cuts, starts and controls

For each improved checkpoint prefix that changes at least one key, restore the starting recording at a range of offsets from its own checkpoint. Keep the observed prefix, the car state and elapsed time fixed. Let c be the base checkpoint tick, f the output crossing tick, and t the current elapsed tick. For every integer offset d from −200 through +200 ms, apply the base key at c + d + (t − f), holding the last input if past the end. Negative d starts earlier in the original control stream. The ±200 ms range matches the magnitude of A0's checkpoint allowance. It contains both the checkpoint restart (d = 0) and the same absolute clock (d = f − c) on every selected prefix. Also count the nested ±100 ms set, one original probe interval each way.

Remove intermediate checkpoint pruning. Stop at the finish or 2 s after the starting lap's time. Run on 164 distinct improved forward prefixes (161 ahead), three improved A0 prefixes, and six intact starting laps. Collapse identical prefixes only when track, start, cut tick and input bytes all agree. Show the 179 forward output rows separately when comparing against their own improvements. Do not treat shared prefixes or offsets as independent experiments.

## Checks and outcomes

Restore a snapshot at the cut and record all 401 outcomes. Require the zero-offset result to equal the existing unpruned full replay, and the output's own suffix to reproduce its finish. Confirm each finishing offset from frame zero without snapshots and through the game's own offline verification. Record no inputs, tracks or player identities. Report how many prefixes admit at least one finish, any faster time than the start and full retention of the original gain. If outputs sharing a prefix achieved different gains, compute full retention per output and use the highest original gain for the distinct-prefix summary. Include failures in all denominators.

This is a bound over a finite family of continuations of already selected prefixes. The offset may be chosen with hindsight and no budget is claimed for choosing it. It neither changes the original search methods nor supplies new observations for their superiority tests.

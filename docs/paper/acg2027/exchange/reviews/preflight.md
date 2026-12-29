# Preparatory checks

These are internal working notes for the author. The roles were performed by AI assistants within the local project. This stage reviewed the design and intended format before the completed-paper critique.

## Conference and presentation

The ACG reader checked the [call](https://easychair.org/cfp/acg2027), [Springer proceedings instructions](https://link.springer.com/series/558/information-for-authors-and-editors), 2026 template and publisher guidance. The December template's class and bibliography style matched the current official files byte for byte. The manuscript uses version 2.25 dated 3 September 2026. The official sample uses the same page size. Keep the stock 12.2 cm by 19.3 cm body, 150–250 words in the abstract, title-case numbered headings, identified first page and within-limit declarations and references. Author responsibility and meaningful personal revision remain for Sam. The [author guide](../author-review.md) records the disclosure task.

## Game search

The search reader objected that losing a long open-loop lap after an early edit says little about a real planner's ability to recover. We specified matched short assignments, with the same remaining opportunities under each duration. A second objection concerned real search methods that can edit an inherited sequence. We added one equal-count replacement policy after the identical three-second handoff. The planner has access to a verified solution on the other branch. It keeps the score and reference fixed. We also chose fixed late cuts on the same 122 pairs, with a separate count of changes to controls actually applied.

## Evidence and replication

The evidence reader reconstructed the design before looking at outcomes. All 200 input records, 244 donor links, schedule hashes, split charges and 2,014 cumulative draw counts agreed. The retained decision rank and the action taken are distinct for the forced and uniform controllers. A tied zero score in a real pool demonstrated the importance of the actual tolerance check. We record forced actions by their selected index.

The analyst checked the orientation of the separation measure. The release-time score refers to the starting lap. For the same-tick distance between the two cars under a common continuation we join the historical snapshots by donor and verify prefix hashes. We record the distance-file hashes separately. The later audit identified a possible discrepancy between a full proposal and the actions actually executed in a shortened final segment. Before the editable and fresh release outcomes we added applied-length checks to the [editable plan](../editable-plan.md), recorder and synthetic tests. This changes no action or outcome. The numerical checks distinguish early exits from later search failures. The editable export requires a separate comparison with the complete release file.

## Reproducibility boundary

Ten historical searches reproduced with identical selected indices, cumulative random draws, downstream charges, complete input hashes and times, before starting fresh recovery jobs. The original analyses and synthetic tests also ran on reduced data outside the research tree. These checks establish agreement with the records, subject to the shared engine limitation described in the paper.

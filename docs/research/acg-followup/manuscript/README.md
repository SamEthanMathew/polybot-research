# Rebuild the ACG manuscript

The [article](build/paper.pdf) and [numerical supplement](build/appendix.pdf) compile separately. Run `make both` in this directory. The [source notes](source-notes.txt) explain the tools and the purpose of the generated files. The article uses the supplied LNCS class, bibliography style and text dimensions. The supplement is a separate research document with a linked index.

The [December 28–29 record](../work-log-28.md) distinguishes earlier observations, further experiments and retrospective calculations. Earlier [interim PDFs](../snapshots/) go with their own checksums and versions. The [original conference candidate](../../../paper/acg2027/exchange/paper.pdf) remains available. The [reference notes](reference-audit.md) link to cited publications, reports and software.

## Source and evidence checks

From the repository root the following commands operate locally.

```sh
make -C docs/research/acg-followup/manuscript both
python3 -B tools/acg_followup_paper_package.py --check-only
python3 -B tools/acg_followup_submission.py
python3 -B tools/acg_followup_verify.py
python3 -B tools/acg_author_bundle.py
```

The source check builds both PDFs in an empty directory. It compares extracted text, every page rendered at 115 dpi, references and figure descriptions. It checks page count, author, TeX diagnostics and embedded fonts. The submission command compares the form text with the article. The numerical check uses the reduced records. It cannot authenticate their private sources or rerun the game's physics.

The last command also tests the original replication archive in isolation, compares the article's tables and plots against their numerical sources, regenerates follow-up plots and the interactive comparison, and checks the files assembled for the author. Its `--write` option builds a new local review archive. Previous dated snapshots and the original replication archive stay intact. Use the same environments as the [numerical guide](../numerical-package.md) and the [earlier archive](../../../paper/acg2027/exchange/replication.md) for the respective plots.

On the research machine, `.venv/bin/python -B tools/acg_window_check.py` opens the local comparison in an offline Chromium process. It exercises each pair, guide, stream and sharing requirement against independently calculated results. The [numerical guide](../numerical-package.md) explains how to generate the comparison from the reduced archive without running the game.

The [author checklist](../AUTHOR-REVIEW.md) covers the decisions necessary before submission. The opinions in [reviews](reviews/) are internal critiques tied to specific manuscript versions.

The current article includes the four-position test on the 69 Fresh pairs and a retrospective ordered search that charges every failed query. The new figures compare shared positions and show the full range across fixed search orders. The separate companion details both predictions and sensitivity to repeated openings.

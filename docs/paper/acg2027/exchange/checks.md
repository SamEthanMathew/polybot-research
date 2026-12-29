# Checks for the ACG exchange paper

These are local checks for the manuscript and its numerical evidence. A passing numerical audit does not establish that simulation inputs or game physics are independently correct.

Use Linux, CPython 3.12.3 and Node 24.11.1 for the research checkout. The numerical package pins its Python dependencies in `requirements.txt`. The typesetting build uses the included stock Springer LNCS class and style, pdfLaTeX and BibTeX. The repository-specific acquisition manifests also fingerprint the starting data, scripts, runtime and Git revision. Preserve them throughout collection.

```sh
export PATH="$HOME/.local/node/bin:$PATH"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
.venv/bin/python tools/acg_exchange_review.py
.venv/bin/python tools/acg_exchange_origin.py --repo .cache/polytrack-tas
.venv/bin/python tools/acg_exchange_verify.py --figures --tests --report
.venv/bin/python tools/acg_exchange_build.py --draft
.venv/bin/python tools/acg_exchange_build.py --write
.venv/bin/python tools/acg_exchange_build.py
```

The final build checks the runtime totals against the rendered PDF, regenerates the submission abstract and packages a source archive. Check its isolated rebuild against the submitted PDF and run the numerical verification from an extracted replication archive. Inspect the complete final PDF, its figures, captions, references, author details and machine-generated alternative-text file. Review the recorded internal critiques on the exact final PDF. See `replication.md` for interpretation of the ledgers, checksums and the independent JavaScript runtime.

Experiment drivers resume only complete checkpoint files. An interrupted run is rerun in full. The reduced analysis contains no private recordings. Do not upload automated runs to game servers.

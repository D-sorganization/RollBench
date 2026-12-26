# Provenance: original intake

This note records where the RollBench v0.1 files in this repository came
from, so the intake can be checked without access to any private chat,
library, or mailbox.

## Source

- Received 2026-12-26.
- A user-authorized, AI-generated (ChatGPT) prototype archive labelled
  MIT, received as `RollBench-v0.1.zip`.
- Archive size: 152,645 bytes.
- Archive SHA-256:
  `05ed30ab18003e5af985bb1e9c7e0a4d967da75dd61d6b6fb604577c9f13d63f`

No private chat URLs, library IDs, or email identities are recorded in
this public note or in the manifest below.

## Per-file comparison

- Manifest: `docs/rollbench-original-intake-provenance.csv`
  (SHA-256 of the CSV file itself:
  `cacf1af95f970a60c153d767b7d3ce7b5f8d774f27dac3e0cbea762057df2b0d`)
- The manifest lists, for each original file, its byte size, its
  SHA-256 in the original archive, its original git blob SHA-1, and its
  git blob SHA-1 in the intake commit `ce04313`.
- Result: 23 of the 24 original files match the intake commit
  byte-for-byte (`comparison = exact`, plus the separately delivered
  external guide PDF).
- The one intentional difference is `.gitignore`
  (`comparison = intentional_merge`): the original file merged with the
  repository seed privacy rules (private calibration, recordings, and
  local configs stay out of git).
- `.github/workflows/ci.yml` is repository CI (`repo_ci_not_zip`), not a
  file from the original archive.

## Generated and binary artifacts

The generated viewer `RollBench-Review.html` and `docs/RollBench-Guide.pdf`
were part of the original archive and the first intake. The second guide,
`docs/RollBench-Guide-external.pdf`, was supplied separately alongside the
intake, not from the ZIP (manifest: `exact_separate_deliverable`); its
bytes still match the first intake exactly. All three are build outputs
or release artifacts, so a follow-up commit removes them from git
tracking. Their original bytes are recorded in the manifest above and
preserved privately by the project owner for a future vetted release;
they are not yet qualified for unqualified public release, and none has
been released yet.

- Regenerate the viewer from tracked source with `python make_review.py`
  (it reads `panel.html` and writes `RollBench-Review.html` locally;
  the output is git-ignored).
- The app's `/guide` endpoint returns 404 when the guide PDF is absent
  from a checkout, instead of failing.

## License note

The original archive carries the MIT License text in `LICENSE`
("Copyright (c) 2026 RollBench contributors"), as recorded per-file in
the manifest. NumPy and OpenCV are separate pinned dependencies
(`requirements.txt`), not vendored copies.

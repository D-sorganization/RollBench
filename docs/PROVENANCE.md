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
- Result at the intake commit `ce04313`: 23 of the 24 original files
  match byte-for-byte (`comparison = exact`, plus the separately
  delivered external guide PDF).
- The one intentional difference at `ce04313` is `.gitignore`
  (`comparison = intentional_merge`): the original file merged with the
  repository seed privacy rules (private calibration, recordings, and
  local configs stay out of git).
- `.github/workflows/ci.yml` is repository CI (`repo_ci_not_zip`), not a
  file from the original archive.

## Differences at current head

The manifest above compares the archive with `ce04313` only. At the
current head, later commits and this fix have changed the picture:

- 2 of the 24 archive files are no longer tracked: the generated
  `RollBench-Review.html` and `docs/RollBench-Guide.pdf`. The
  separately delivered `docs/RollBench-Guide-external.pdf` is also
  untracked (see below).
- 7 of the remaining tracked archive files differ from the archive:
  `.gitignore` (seed privacy merge, as above), `LICENSE` (see the
  license note below), `README.md` (provenance wording correction
  after `ce04313`, and guide references reworded now that the guide
  is absent from a checkout), `app.py` (`/guide` returns 404 when the
  guide PDF is absent), `panel.html` (the "Build guide" button, which
  linked to that 404, removed), `docs/Measurement.md` (guide page
  reference removed), and `tests/test_project.py` (tests for the
  license notices, the dead guide link, and the `/guide` 404).
- The other 15 tracked archive files remain byte-for-byte exact.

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
("Copyright (c) 2026 RollBench contributors"), and the manifest row
for `LICENSE` is `exact` at `ce04313`. The repository seed `main`
already carried its own notice ("Copyright (c) 2026 D-sorganization")
in the same file, so the current head keeps both notices, one line
each: the seed notice is preserved and the archive notice sits beside
it. `LICENSE` at current head is therefore an `intentional_merge`
against the archive, counted among the 7 differing files above.
NumPy and OpenCV are separate pinned dependencies
(`requirements.txt`), not vendored copies.

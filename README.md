# SWYNEX: Build CI tests (simulated project, synthetic data)

Lint and test gates for the delivery pipeline project, built with GitHub Actions.

![CI workflow](docs/workflow.png)

## Gates (`.github/workflows/ci.yml`)
Runs on every push and pull request.
1. **lint**: `ruff check .` (errors, unused imports, import order, line length).
2. **test** (only if lint passes): unit and data tests, build (`output/summary.json`),
   then the sample build cases. Evidence is uploaded as the `ci-evidence` artifact.

## Run locally
Needs Python 3.8+. From the project folder:

    python -m pip install -r requirements-ci.txt
    python -m ruff check .
    python -m unittest discover -s tests -v
    python src/build.py
    python ci/run_cases.py

## Sample build cases
`ci/run_cases.py` copies the project to a temporary folder, makes one synthetic change and runs
the same gates. A case shows PASS when the expected gate (and message) was observed.

| ID | Change | Expected |
|---|---|---|
| T01 | none | all gates pass |
| T02 | empty data file | test gate fails |
| T02b | blank duration | test gate fails |
| T03 | duration -5 | test gate fails |
| T04 | unused import | lint gate fails |
| T05 | wrong total in code | test gate fails |

Results: `output/validation-results.csv`; logs: `evidence/`.

## Input and assumptions
`input/` holds the supplied files, unchanged. `data/pipeline-runs.csv` and `src/validate.py` come
from my Task 1 (repo-workflow). No data values were changed.
The first lint run found 3 style issues in the Task 1 `validate.py` (combined imports, import
order, a long line); they were fixed without changing its rules. `mock-input.json` is kept for reference.
Fields: run_id (`RUN-0001`, unique), stage (received, processing, shipped, complete), status
(open, pending, closed), duration_seconds (whole seconds, 0 or more), version (`Version N`).
These rules are my assumptions; the data dictionary does not define allowed values.
Missing values fail the gate and are never filled in.

## Decisions
- GitHub Actions for CI; Python `unittest` needs no extra test package.
- One pinned tool (`ruff==0.6.9`).
- The cases call the same commands as the workflow, so they can be reproduced locally.

## Limitations
- The CI config does not block merging by itself; that needs a branch rule requiring the checks.
- Actions are pinned to major versions, not commit hashes.
- The local case runner repeats the gate commands; a change to `ci.yml` must be copied into it.
- Small synthetic data set; no coverage measurement or deployment step.

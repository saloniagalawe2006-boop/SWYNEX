# SWYNEX: Validate deployment and rollback (simulated project, synthetic data)

Deploys releases of a small pipeline service locally and rolls back when a release is bad.

![Workflow](docs/workflow.png)

## Run
Needs Python 3.8+. No packages or Docker.

    python deploy/run_demo.py

Logs go to `evidence/` (`deployment.log` is the full timeline) and results to
`output/validation-results.csv`. Running it again overwrites them. The GitHub Actions workflow
runs the same command and uploads the `rollback-evidence` artifact.

## How it works
Each release is its own folder (code and data). To deploy, the live process is stopped and the new
one started on the same port. It must pass a health check (correct release answers) and a smoke
test (`/summary` totals match totals calculated from the release data). If either fails, the last
good release is restarted and checked again.

## Cases
| ID | Release | Expected |
|---|---|---|
| T01 | v1.0.0 good | deployed |
| T02 | v1.1.0 good | deployed |
| T03 | v1.2.0 empty data | rolled back to v1.1.0 |
| T04 | v1.3.0 blank duration | rolled back to v1.1.0 |
| T05 | v1.4.0 duration -5 | rolled back to v1.1.0 |
| T06 | v1.5.0 wrong totals in code | rolled back to v1.1.0 |
| T07 | v9.9.9 missing | refused, v1.1.0 stays live |
| T08 | manual rollback | v1.0.0 live |

Bad releases are synthetic and created only in a temporary folder. v1.0.0 and v1.1.0 have the same
content and differ only in version label.

## Input, changes and assumptions
`input/` holds the supplied files, unchanged; no data values were edited. The app comes from
Task 3; the only change is that `/health` now reports the release version.
Fields: run_id (`RUN-0001` style, unique), stage (received, processing, shipped, complete),
status (open, pending, closed), duration_seconds (whole seconds, 0 or more), version
(`Version N`, a data value, not the release version). These rules are my assumptions.
Missing values are rejected, never filled in.

## Limitations
- Local processes, not containers or a cloud service.
- Stop-then-start causes a short outage; blue-green deployment would reduce it.
- Release state is held only while the demo runs.
- No database or data migration, so rollback only restores code and the data file.

# SWYNEX: Containerize demo (simulated project, synthetic data)

A small read-only web service for the pipeline data, running as a non-root container.

![Workflow](docs/workflow.png)

## Run (Docker Desktop or Docker Engine)

    docker compose up --build

Open http://127.0.0.1:8080/health and http://127.0.0.1:8080/summary. Stop with `Ctrl+C`, then
`docker compose down`. To change settings, copy `.env.example` to `.env`.

## Environment configuration

| Variable | Default | Rule |
|---|---|---|
| APP_ENV | dev | dev, test or prod |
| APP_PORT | 8080 | 1024-65535 (port inside the container; compose expects 8080) |
| DATA_PATH | /data/pipeline-runs.csv | must be set and readable |
| HOST_PORT | 8080 | compose only: port on your computer |

An invalid setting or invalid data stops the container with `STARTUP FAILED`.

## Security choices
Runs as uid 10001; app files are owned by root; compose uses a read-only filesystem, drops all
Linux capabilities and publishes only on 127.0.0.1. `.dockerignore` sends only app code and data.

## Tests
    python tests/run_tests.py

Needs Python 3.8+ and a running Docker. Cases: T01 normal, T02 empty data, T02b missing setting,
T03 negative duration, T04 invalid port, T05 non-root user, T06 environment override.
Results go to `output/validation-results.csv` and `evidence/`. The GitHub Actions workflow runs
the same script and uploads them as `container-evidence`.

## Input, changes and assumptions
`input/` holds the supplied files, unchanged. `app/validate.py`, `app/build.py` and the working
data come from Task 2; no data values were changed. New here: the web service, container files
and tests. Data rules (my assumptions): run_id `RUN-0001` style and unique; stage received,
processing, shipped or complete; status open, pending or closed; duration_seconds a whole number
of 0 or more; version `Version N`. Missing values are rejected, never filled in.

## Limitations
- A demo server: no authentication or HTTPS; not for production.
- The base image tag `python:3.12-slim` is not pinned to a digest and no vulnerability scan is run.
- Data is read once at startup; restart after changing it.

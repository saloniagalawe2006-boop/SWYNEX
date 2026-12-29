"""Build the image, run the validation cases with Docker and write the evidence."""
import csv
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMAGE = "swynex-demo:test"
NAME = "swynex-demo-test"
results = []


def docker(*args):
    done = subprocess.run(["docker", *args], cwd=ROOT, text=True, encoding="utf-8",
                          errors="replace", stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return done.returncode, done.stdout.strip()


def record(case_id, name, expected, observed, passed, log):
    evidence = f"evidence/{case_id}.log"
    (ROOT / evidence).write_text(f"{case_id} {name}\nExpected: {expected}\n\n{log}\n",
                                 encoding="utf-8")
    status = "PASS" if passed else "FAIL"
    results.append([case_id, name, expected, observed, status, evidence])
    print(f"{case_id:5}{status}  {name}: {observed}")


def serve_case(case_id, name, app_env):
    docker("rm", "-f", NAME)
    code, log = docker("run", "-d", "--name", NAME, "--read-only", "--cap-drop=ALL",
                       "-e", f"APP_ENV={app_env}", "-p", "127.0.0.1::8080", IMAGE)
    health = summary = ""
    if code == 0:
        for _ in range(20):
            try:
                address = docker("port", NAME, "8080/tcp")[1].splitlines()[0]
                base = f"http://{address}"
                health = urllib.request.urlopen(base + "/health", timeout=2).read().decode()
                summary = urllib.request.urlopen(base + "/summary", timeout=2).read().decode()
                break
            except (OSError, IndexError, ValueError):
                time.sleep(0.5)
    passed = f'"environment": "{app_env}"' in health and '"records": 24' in summary
    log += f"\n/health: {health}\n/summary: {summary}\n{docker('logs', NAME)[1]}"
    record(case_id, name, f"Serves 24 records with environment {app_env}",
           f"health={health or 'no reply'}", passed, log)
    docker("rm", "-f", NAME)


def fail_case(case_id, name, message, *options):
    docker("rm", "-f", NAME)
    code, log = docker("run", "--name", NAME, *options, IMAGE)
    docker("rm", "-f", NAME)
    lines = [line for line in log.splitlines() if "STARTUP FAILED" in line]
    observed = f"exit {code}; {lines[0] if lines else 'no startup message'}"
    record(case_id, name, f"Container stops with error containing '{message}'", observed,
           code == 1 and message in log, f"Exit code: {code}\n{log}")


def data_mount(folder, filename, content):
    path = Path(folder) / filename
    path.write_bytes(content)
    path.chmod(0o644)  # the non-root user must be able to read it
    return f"type=bind,source={path},target=/data/pipeline-runs.csv,readonly"


def main():
    (ROOT / "evidence").mkdir(exist_ok=True)
    (ROOT / "output").mkdir(exist_ok=True)
    code, log = docker("build", "-t", IMAGE, ".")
    (ROOT / "evidence" / "build.log").write_text(log, encoding="utf-8")
    if code:
        print(log)
        return "Image build failed. Is Docker running?"

    original = (ROOT / "data" / "pipeline-runs.csv").read_bytes()
    serve_case("T01", "Normal input", "dev")
    with tempfile.TemporaryDirectory() as folder:
        os.chmod(folder, 0o755)
        fail_case("T02", "Empty input", "input is empty",
                  "--mount", data_mount(folder, "empty.csv", b""))
        fail_case("T02b", "Missing setting", "DATA_PATH is missing", "-e", "DATA_PATH=")
        bad = original.replace(b",41,", b",-5,", 1)
        fail_case("T03", "Data constraint violation", "whole number of seconds",
                  "--mount", data_mount(folder, "bad.csv", bad))
    fail_case("T04", "Invalid port setting", "APP_PORT must be", "-e", "APP_PORT=80")

    code, out = docker("run", "--rm", IMAGE, "id")
    record("T05", "Non-root user", "uid=10001, not root", out,
           code == 0 and out.startswith("uid=10001"), out)
    serve_case("T06", "Environment override", "prod")

    with open(ROOT / "output" / "validation-results.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["test_id", "test_case", "expected", "observed", "pass_fail", "evidence"])
        writer.writerows(results)
    return 0 if all(row[4] == "PASS" for row in results) else 1


if __name__ == "__main__":
    sys.exit(main())

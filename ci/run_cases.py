"""Run sample build cases through the same gates the CI workflow uses.

Each case is a temporary copy of the project with one synthetic change.
"""
import csv
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GATES = [
    ("lint", [sys.executable, "-m", "ruff", "check", "--no-cache", "."]),
    ("test", [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-v"]),
    ("build", [sys.executable, "-B", "src/build.py"]),
]
DATA = "data/pipeline-runs.csv"


def replace_first(old, new):
    def change(project):
        path = project / DATA
        content = path.read_bytes()
        assert old in content
        path.write_bytes(content.replace(old, new, 1))
    return change


def empty_data(project):
    (project / DATA).write_bytes(b"")


def add_unused_import(project):
    path = project / "src" / "build.py"
    path.write_text("import os\n" + path.read_text())


def break_total(project):
    path = project / "src" / "build.py"
    path.write_text(path.read_text().replace('int(r["duration_seconds"]) for', "1 for"))


# id, name, change, gate expected to fail (None = all pass), text expected in output
CASES = [
    ("T01", "Normal input", lambda project: None, None, '"records": 24'),
    ("T02", "Empty input", empty_data, "test", "input is empty"),
    ("T02b", "Missing value", replace_first(b",41,", b",,"), "test",
     "missing value for duration_seconds"),
    ("T03", "Constraint violation", replace_first(b",41,", b",-5,"), "test",
     "whole number of seconds"),
    ("T04", "Lint error (unused import)", add_unused_import, "lint", "F401"),
    ("T05", "Code bug (wrong total)", break_total, "test", "test_summary"),
]


def run_case(change):
    with tempfile.TemporaryDirectory() as tmp:
        project = Path(tmp) / "project"
        shutil.copytree(ROOT, project, ignore=shutil.ignore_patterns(
            ".git", "evidence", "output", "__pycache__"))
        change(project)
        log, failed = "", None
        for name, command in GATES:
            done = subprocess.run(command, cwd=project, text=True,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            log += f"--- gate: {name} (exit {done.returncode}) ---\n{done.stdout}\n"
            if done.returncode:
                failed = name
                break
        return failed, log.replace(str(project), "<project>").replace(tmp, "<tmp>")


def main():
    (ROOT / "evidence").mkdir(exist_ok=True)
    (ROOT / "output").mkdir(exist_ok=True)
    results = []
    for case_id, name, change, expected_gate, text in CASES:
        failed, log = run_case(change)
        expected = f"{expected_gate} gate fails" if expected_gate else "All gates pass"
        observed = f"{failed} gate fails" if failed else "All gates pass"
        status = "PASS" if failed == expected_gate and text in log else "FAIL"
        evidence = f"evidence/{case_id}.log"
        (ROOT / evidence).write_text(log, encoding="utf-8")
        results.append([case_id, name, expected, observed, status, evidence])
        print(f"{case_id:5}{status}  expected: {expected:17} observed: {observed}  ({name})")
    with open(ROOT / "output" / "validation-results.csv", "w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["test_id", "test_case", "expected", "observed", "pass_fail", "evidence"])
        writer.writerows(results)
    return 0 if all(row[4] == "PASS" for row in results) else 1


if __name__ == "__main__":
    sys.exit(main())

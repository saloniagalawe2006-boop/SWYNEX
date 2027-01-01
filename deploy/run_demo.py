"""Run the deployment and rollback cases and record the logs."""
import csv
import platform
import shutil
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
from deployer import Deployer  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def main():
    for name in ("evidence", "output"):
        (ROOT / name).mkdir(exist_ok=True)
    original = (ROOT / "data" / "pipeline-runs.csv").read_bytes()
    results = []

    with tempfile.TemporaryDirectory() as work:
        dep = Deployer(work)
        dep.log(f"Environment: local preview, {platform.system()}, "
                f"Python {platform.python_version()}, port {dep.port}")

        def change(old, new):
            assert old in original
            return original.replace(old, new, 1)

        dep.package("v1.0.0", ROOT / "app", original)
        dep.package("v1.1.0", ROOT / "app", original)
        # Synthetic bad releases
        dep.package("v1.2.0", ROOT / "app", b"")
        dep.package("v1.3.0", ROOT / "app", change(b",41,", b",,"))
        dep.package("v1.4.0", ROOT / "app", change(b",41,", b",-5,"))
        bug = dep.package("v1.5.0", ROOT / "app", original) / "build.py"
        code = bug.read_text()
        assert 'int(r["duration_seconds"]) for' in code
        bug.write_text(code.replace('int(r["duration_seconds"]) for', "1 for"))

        def case(case_id, name, action, outcome, live, message=""):
            start = len(dep.lines)
            result = action()
            new_lines = dep.lines[start:]
            served = dep.get("/health")["release"] if dep.process else "none"
            passed = result == outcome and served == live and any(message in x for x in new_lines)
            expected = f"{outcome}; live release {live}"
            observed = f"{result}; live release {served}"
            evidence = f"evidence/{case_id}.log"
            text = "\n".join([f"{case_id} {name}", f"Expected: {expected}",
                              f"Observed: {observed}", "", *new_lines, ""])
            (ROOT / evidence).write_text(text.replace(work, "<workdir>"), encoding="utf-8")
            status = "PASS" if passed else "FAIL"
            results.append([case_id, name, expected, observed, status, evidence])
            print(f"{case_id:5}{status}  {name}: {observed}")

        try:
            case("T01", "Normal first deployment", lambda: dep.deploy("v1.0.0"),
                 "deployed", "v1.0.0")
            case("T02", "Normal upgrade", lambda: dep.deploy("v1.1.0"), "deployed", "v1.1.0")
            case("T03", "Empty input", lambda: dep.deploy("v1.2.0"),
                 "rolled-back", "v1.1.0", "input is empty")
            case("T04", "Missing value", lambda: dep.deploy("v1.3.0"),
                 "rolled-back", "v1.1.0", "missing value for duration_seconds")
            case("T05", "Constraint violation", lambda: dep.deploy("v1.4.0"),
                 "rolled-back", "v1.1.0", "whole number of seconds")
            case("T06", "Healthy but wrong totals", lambda: dep.deploy("v1.5.0"),
                 "rolled-back", "v1.1.0", "smoke test failed")
            case("T07", "Release does not exist", lambda: dep.deploy("v9.9.9"),
                 "refused", "v1.1.0", "does not exist")
            case("T08", "Manual rollback", dep.rollback, "deployed", "v1.0.0",
                 "MANUAL ROLLBACK")
        finally:
            dep.stop()
            timeline = "\n".join(dep.lines).replace(work, "<workdir>") + "\n"
            (ROOT / "evidence" / "deployment.log").write_text(timeline, encoding="utf-8")

    with open(ROOT / "output" / "validation-results.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["test_id", "test_case", "expected", "observed", "pass_fail", "evidence"])
        writer.writerows(results)
    shutil.rmtree(ROOT / "app" / "__pycache__", ignore_errors=True)
    return 0 if len(results) == 8 and all(row[4] == "PASS" for row in results) else 1


if __name__ == "__main__":
    sys.exit(main())

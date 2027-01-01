"""Local deployment with health check, smoke test and automatic rollback."""
import csv
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # never proxy localhost


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class Deployer:
    """Runs one live release at a time on a fixed local port."""

    def __init__(self, workdir):
        self.releases = Path(workdir) / "releases"
        self.releases.mkdir(parents=True)
        self.port = free_port()
        self.process = None
        self.current = None
        self.previous = None
        self.lines = []

    def log(self, message):
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
        self.lines.append(f"{stamp} {message}")

    def package(self, version, app_dir, data):
        """Store a release as its own folder so an older one stays untouched."""
        folder = self.releases / version
        shutil.copytree(app_dir, folder, ignore=shutil.ignore_patterns("__pycache__"))
        (folder / "data.csv").write_bytes(data)
        return folder

    def get(self, path):
        with OPENER.open(f"http://127.0.0.1:{self.port}{path}", timeout=2) as reply:
            return json.load(reply)

    def stop(self):
        if self.process:
            self.process.terminate()
            self.process.wait(timeout=10)
            self.process = None

    def start(self, version):
        folder = self.releases / version
        env = dict(os.environ, APP_ENV="test", APP_PORT=str(self.port),
                   DATA_PATH=str(folder / "data.csv"), RELEASE_VERSION=version)
        with open(folder / "server.log", "w") as output:
            self.process = subprocess.Popen([sys.executable, "-B", "server.py"], cwd=folder,
                                            env=env, stdout=output, stderr=subprocess.STDOUT)

    def check(self, version):
        """Return None if the running release is good, otherwise the reason it is not."""
        folder = self.releases / version
        for _ in range(50):
            if self.process.poll() is not None:
                errors = [line for line in (folder / "server.log").read_text().splitlines()
                          if "STARTUP FAILED" in line]
                return errors[0] if errors else f"process exited with {self.process.returncode}"
            try:
                health = self.get("/health")
                break
            except OSError:
                time.sleep(0.1)
        else:
            return "health check timed out"
        if health.get("release") != version:
            return f"health check answered by wrong release: {health.get('release')}"
        self.log(f"  health check ok: {health}")
        with open(folder / "data.csv", encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        expected = (len(rows), sum(int(row["duration_seconds"]) for row in rows))
        summary = self.get("/summary")
        actual = (summary["records"], summary["total_duration_seconds"])
        if actual != expected:
            return (f"smoke test failed: (records, total seconds) is {actual}, "
                    f"expected {expected}")
        self.log(f"  smoke test ok: records={actual[0]} total_duration_seconds={actual[1]}")
        return None

    def deploy(self, version):
        """Return 'deployed', 'rolled-back', 'failed' or 'refused'."""
        self.log(f"DEPLOY {version} requested (live: {self.current or 'none'})")
        if not (self.releases / version / "server.py").is_file():
            self.log(f"  refused: release {version} does not exist; live release untouched")
            return "refused"
        self.stop()
        self.start(version)
        reason = self.check(version)
        if reason is None:
            self.previous, self.current = self.current, version
            self.log(f"  SUCCESS: {version} is live")
            return "deployed"
        self.log(f"  FAILED: {reason}")
        self.stop()
        if self.current is None:
            self.log("  no earlier release to roll back to; nothing is live")
            return "failed"
        self.log(f"ROLLBACK to {self.current}")
        self.start(self.current)
        again = self.check(self.current)
        if again:
            raise RuntimeError(f"rollback to {self.current} failed: {again}")
        self.log(f"  ROLLBACK COMPLETE: {self.current} is live")
        return "rolled-back"

    def rollback(self):
        """Manual rollback to the release that was live before the current one."""
        if self.previous is None:
            self.log("ROLLBACK refused: there is no previous release")
            return "refused"
        self.log(f"MANUAL ROLLBACK from {self.current} to {self.previous}")
        return self.deploy(self.previous)

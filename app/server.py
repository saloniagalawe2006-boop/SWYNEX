"""Small read-only HTTP demo. All settings come from environment variables."""
import json
import os
import signal
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from build import summarize

ENVIRONMENTS = {"dev", "test", "prod"}


def load_config(env):
    app_env = env.get("APP_ENV", "dev")
    if app_env not in ENVIRONMENTS:
        raise ValueError(f"APP_ENV must be dev, test or prod, not '{app_env}'")
    port = env.get("APP_PORT", "8080")
    if not (port.isdecimal() and 1024 <= int(port) <= 65535):
        raise ValueError(f"APP_PORT must be a number from 1024 to 65535, not '{port}'")
    data_path = env.get("DATA_PATH", "")
    if not data_path:
        raise ValueError("DATA_PATH is missing or empty")
    return app_env, int(port), Path(data_path)


def main():
    try:
        app_env, port, data_path = load_config(os.environ)
        summary = summarize(data_path.read_text(encoding="utf-8"))
    except (ValueError, OSError) as error:
        sys.exit(f"STARTUP FAILED: {error}")

    routes = {
        "/health": {"status": "ok", "environment": app_env,
                    "release": os.environ.get("RELEASE_VERSION", "unversioned")},
        "/summary": summary,
    }

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = routes.get(self.path)
            payload = json.dumps(body or {"error": "not found"}).encode()
            self.send_response(200 if body else 404)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))  # clean stop with docker stop
    print(f"Serving {summary['records']} records on port {port} ({app_env})", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()


if __name__ == "__main__":
    main()

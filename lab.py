"""ClassMind. Local browser lab and standalone offline dashboard (Python 3.12)."""

import argparse
import base64
import json
import os
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from random import Random

from analysis import ROOT, SOURCES, datasets
from research import paired


def page(paths=SOURCES, live=False):
    data = {
        "studies": list(datasets(paths)),
        "live": live,
        "rng": Random(1701).getstate()[1][:-1],
    }
    if not live:
        data["worker"] = (ROOT / "web/python-worker.js").read_text(encoding="utf-8")
        data["modules"] = {
            name: (ROOT / name).read_text(encoding="utf-8")
            for name in ("model.py", "research.py")
        }
    template = (ROOT / "web/lab.html").read_text(encoding="utf-8")
    script = (ROOT / "web/lab.js").read_text(encoding="utf-8")
    board = base64.b64encode((ROOT / "web/class.png").read_bytes()).decode()
    return (
        template.replace("BOARD_PNG", board)
        .replace("/* SCRIPT */", script)
        .replace("CLASSMIND_DATA", json.dumps(data).replace("<", r"\u003c"))
    )


def validate(args):
    bounds = {
        "seed": (0, 10**9),
        "count": (1, 100),
        "train": (0, 1000),
        "test": (1, 100),
    }
    if not isinstance(args, dict) or set(args) != {*bounds, "cost"}:
        raise ValueError
    for key, (lo, hi) in bounds.items():
        if type(args[key]) is not int or not lo <= args[key] <= hi:
            raise ValueError
    if type(args["cost"]) not in (int, float) or not 0 <= args["cost"] <= 1:
        raise ValueError


class Lab(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/":
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(self.server.html)))
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(self.server.html)

    def send_event(self, **event):
        self.wfile.write((json.dumps(event) + "\n").encode())

    def do_POST(self):
        # Accept the local page or this specific private Codespaces forwarded port.
        if (
            self.path != "/run"
            or self.headers.get("Origin") not in self.server.origins
            or self.headers.get("Content-Type") != "application/json"
        ):
            return self.send_error(403)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 1024:
                raise ValueError
            args = json.loads(self.rfile.read(size))
            validate(args)
        except ValueError:
            return self.send_error(400)
        if not self.server.busy.acquire(blocking=False):
            return self.send_error(409)
        try:
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            for seed in range(args["seed"], args["seed"] + args["count"]):
                self.send_event(seed=seed, step=0)
                data = paired(
                    seed,
                    args["train"],
                    args["test"],
                    args["cost"],
                    lambda step, seed=seed: self.send_event(seed=seed, step=step),
                )
                self.send_event(row=dict(seed=seed, **data))
            self.send_event(done=True)
        except ConnectionError:
            pass  # The user stopped or closed the tab.
        finally:
            self.server.busy.release()


def server(paths=SOURCES, port=0):
    html = page(paths, live=True).encode()
    http = ThreadingHTTPServer(("127.0.0.1", port), Lab)
    http.url = f"http://127.0.0.1:{http.server_port}"
    http.origins = {http.url, f"http://localhost:{http.server_port}"}
    name = os.environ.get("CODESPACE_NAME")
    domain = os.environ.get(
        "GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN", "app.github.dev"
    )
    if name and os.environ.get("CODESPACES") == "true":
        http.origins.add(f"https://{name}-{http.server_port}.{domain}")
    http.html = html
    http.busy = threading.Lock()
    return http


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--html", type=Path, help="Build one standalone HTML file and exit"
    )
    parser.add_argument("--csv", type=Path, nargs="+", default=SOURCES)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument(
        "--port", type=int, default=0, help="Local port (0 selects a free port)"
    )
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("--port must be in 0..65535")
    if args.html:
        if args.html.suffix.lower() != ".html":
            parser.error("Use an .html filename")
        args.html.write_text(page(args.csv), encoding="utf-8")
        return
    with server(args.csv, args.port) as http:
        print(f"ClassMind  {http.url}   Ctrl+C to stop", flush=True)
        if not args.no_browser:
            webbrowser.open(http.url)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()

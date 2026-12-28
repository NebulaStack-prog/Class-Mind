"""Regression tests for the experiment pipeline, CSV validation and local lab."""

import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from analysis import SOURCES, datasets, read, summary
from lab import page, server, validate
from research import FIELDS, checkpoints, contrast, paired, save


class ReplicationTests(unittest.TestCase):
    def test_checkpoints_do_not_change_training(self):
        steps = []
        series = checkpoints(18, (0, 3, 5), 2, progress=steps.append)
        self.assertEqual(steps, [3, 5])
        self.assertEqual(series[5], paired(18, 5, 2))
        self.assertEqual(series[0]["E"], series[0]["fixed_on_D"])
        for invalid in [(), (2, 1), (3, 3), (-1,), (90001,)]:
            with self.assertRaises(ValueError):
                checkpoints(1, invalid)

    def test_zero_cost_training(self):
        normal = paired(2000, 6, 2)
        zero = paired(2000, 6, 2, cost=0)
        for data in zero.values():
            self.assertEqual(data["reward"], data["hits"])
        for k in FIELDS[2:]:
            self.assertEqual(normal["E"][k], zero["E"][k])

    def test_protocol_csv(self):
        studies = list(datasets(SOURCES))
        self.assertEqual([s["train"] for s in studies], [300, 0, 25, 100, 300, 300])
        for i, s in enumerate(studies):
            start = 1000 if not i else 2000
            self.assertEqual(
                [r["seed"] for r in s["rows"]], list(range(start, start + 30))
            )
            self.assertEqual((s["test"], s["cost"]), (20, 0 if i == 5 else 0.05))
        for i, value in [(0, 3.141), (4, 3.61675)]:
            effect, ci, _ = contrast(studies[i]["rows"])
            self.assertAlmostEqual(effect, value, places=4)
            self.assertGreater(ci[0], 0)
            _, control, _ = contrast(studies[i]["rows"], "fixed_on_D")
            self.assertLess(control[0], 0)
            self.assertGreater(control[1], 0)
        for a, b in zip(studies[4]["rows"], studies[5]["rows"]):
            self.assertEqual(a["E"]["hits"], b["E"]["hits"])

    def test_csv_errors_and_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "trial.csv"
            series = checkpoints(101, [0, 2], 2, 0.125)
            save(path, [(101, series)], 2, 0.125)
            self.assertEqual(read(path)[2, 2, 0.125][101], series[2])
            self.assertEqual(next(summary(next(datasets([path]))))[-3:-1], ["", ""])
            rows = path.read_text(encoding="utf-8-sig").splitlines()
            for bad in (
                rows[:1],
                rows[:-1],
                rows + [rows[1]],
                [l.replace("0.125", "0.355") for l in rows],
            ):
                path.write_text("\n".join(bad), encoding="utf-8")
                with self.assertRaises(ValueError):
                    read(path)


class BrowserLabTests(unittest.TestCase):
    def test_standalone(self):
        html = page()
        self.assertIn('"live": false', html)
        self.assertIn("data:image/png;base64,iVBOR", html)
        self.assertNotIn("CLASSMIND_DATA", html)

    def test_github_build(self):
        from analysis import ROOT

        html = (ROOT / "docs/index.html").read_text(encoding="utf-8")
        self.assertEqual(
            html, page(), "Rebuild with python lab.py --html docs/index.html"
        )
        self.assertIn("loadPyodide", html)
        self.assertIn("model.py", html)
        self.assertNotIn("loadPyodide", page(live=True))

    @patch.dict(
        "os.environ",
        {
            "CODESPACES": "true",
            "CODESPACE_NAME": "test-project",
            "GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN": "app.github.dev",
        },
    )
    def test_forwarded_port(self):
        with server() as http:
            origin = f"https://test-project-{http.server_port}.app.github.dev"
            self.assertIn(origin, http.origins)
            self.assertNotIn("https://other-8765.app.github.dev", http.origins)
            self.assertEqual(http.server_address[0], "127.0.0.1")

    def test_limit_live_work(self):
        args = {"seed": 0, "count": 1, "train": 0, "test": 1, "cost": 0.05}
        validate(args)
        for k, v in [
            ("count", 101),
            ("seed", True),
            ("test", 0),
            ("train", -1),
            ("cost", float("nan")),
            ("unknown", 1),
        ]:
            with self.assertRaises(ValueError):
                validate({**args, k: v})

    def test_real_request(self):
        with server() as http:
            thread = threading.Thread(target=http.serve_forever, daemon=True)
            thread.start()
            try:
                payload = json.dumps(
                    {"seed": 42, "count": 1, "train": 2, "test": 1, "cost": 0.05}
                ).encode()
                req = Request(
                    http.url + "/run", payload, {"Content-Type": "application/json"}
                )
                with self.assertRaises(HTTPError) as err:
                    urlopen(req, timeout=5)
                self.assertEqual(err.exception.code, 403)
                req.add_header("Origin", http.url)
                with urlopen(req, timeout=10) as response:
                    events = [json.loads(line) for line in response]
                self.assertEqual(events[1], {"seed": 42, "step": 2})
                self.assertEqual(events[-2]["row"], dict(seed=42, **paired(42, 2, 1)))
                self.assertTrue(events[-1]["done"])
            finally:
                http.shutdown()
                thread.join()

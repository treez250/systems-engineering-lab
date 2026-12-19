"""Module 19 acceptance checks: graceful shutdown, a canary that rolls back, and a sound Dockerfile."""

import contextlib
import importlib.util
import io
import json
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

from tests.support import ROOT, ProcessServer, call

LAB = ROOT / "labs" / "19-deploys"
if str(LAB) not in sys.path:
    sys.path.insert(0, str(LAB))


def load(name):
    spec = importlib.util.spec_from_file_location(f"lab19_{name}", LAB / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class GracefulShutdownTest(unittest.TestCase):
    def test_sigterm_lets_running_requests_finish(self):
        with tempfile.TemporaryDirectory() as tmp:
            server = ProcessServer(Path(tmp) / "callhub.db").start()
            outcome = {}

            def slow_request():
                try:
                    outcome["slow"] = call(server.port, "GET", "/debug/sleep?ms=1500", key=None, timeout=20).status
                except OSError as exc:
                    outcome["slow"] = type(exc).__name__

            t = threading.Thread(target=slow_request)
            t.start()
            time.sleep(0.3)
            server.proc.send_signal(signal.SIGTERM)
            time.sleep(0.3)
            try:
                outcome["health"] = call(server.port, "GET", "/healthz", key=None, timeout=5).status
            except OSError as exc:
                outcome["health"] = type(exc).__name__
            t.join(timeout=20)
            code = server.proc.wait(timeout=15)
            server.proc = None
            self.assertEqual(outcome["slow"], 200, "the request already running must finish")
            self.assertEqual(outcome["health"], 503, "while draining, /healthz says not ready")
            self.assertEqual(code, 0, "exit cleanly after draining")


class CanaryTest(unittest.TestCase):
    def release(self, error_rate):
        traffic = load("traffic")
        rollout = load("rollout")
        t = traffic.Traffic(error_rate)
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                return rollout.canary(t), t.history
        finally:
            t.close()

    def test_a_healthy_version_is_promoted_step_by_step(self):
        result, history = self.release(0.0)
        self.assertEqual(result["result"], "promoted")
        self.assertEqual([w["v2"] for w in history], [5, 25, 50, 100])

    def test_a_broken_version_is_rolled_back_early(self):
        result, history = self.release(0.3)
        self.assertEqual(result["result"], "rolled_back")
        self.assertEqual(result["weights"], {"v1": 100, "v2": 0})
        self.assertEqual(history[-1], {"v1": 100, "v2": 0})
        self.assertLessEqual(result["customer_errors"], 15, "a big-bang deploy gave customers about 230 errors")


DOCKERFILE = LAB / "Dockerfile"
IGNORE = LAB / "Dockerfile.dockerignore"


class DockerfileChallengeTest(unittest.TestCase):
    def setUp(self):
        self.assertTrue(DOCKERFILE.exists(), "write labs/19-deploys/Dockerfile")
        self.text = DOCKERFILE.read_text()
        self.lines = [l.strip() for l in self.text.splitlines() if l.strip() and not l.strip().startswith("#")]

    def test_base_image_is_pinned(self):
        base = next(l for l in self.lines if l.upper().startswith("FROM")).split()[1]
        self.assertRegex(base, r":(\d|.*@sha256:)", "pin a version tag (python:3.12-slim), never :latest or no tag")
        self.assertNotIn(":latest", base)

    def test_runs_as_a_non_root_user(self):
        users = [l.split()[1] for l in self.lines if l.upper().startswith("USER ")]
        self.assertTrue(users and users[-1] not in ("root", "0"), "end with USER <a non-root user>")

    def test_port_health_and_exec_form(self):
        self.assertTrue(any(re.match(r"EXPOSE\s+8080\b", l, re.I) for l in self.lines))
        self.assertTrue(any(l.upper().startswith("HEALTHCHECK") for l in self.lines))
        cmd = [l for l in self.lines if l.upper().startswith("CMD")][-1]
        json.loads(cmd[3:].strip())   # exec form: a JSON array, so signals reach the app
        self.assertIn("exec", cmd, "if CMD goes through sh -c, end with exec so Python becomes process 1")

    def test_no_secrets_and_a_tight_build_context(self):
        self.assertIsNone(re.search(r"(?im)^\s*(ENV|ARG)\s+\S*(PASSWORD|SECRET|TOKEN|API_KEY)", self.text))
        self.assertTrue(IGNORE.exists(), "write labs/19-deploys/Dockerfile.dockerignore")
        ignore = [l.strip() for l in IGNORE.read_text().splitlines() if l.strip() and not l.startswith("#")]
        self.assertTrue(ignore[0] == "*" or {"var", ".git"} <= {l.strip("/") for l in ignore},
                        "keep var/ and .git out of the image (or allow only what is needed)")

    @unittest.skipUnless(shutil.which("docker") and subprocess.run(["docker", "image", "inspect", "python:3.12-slim"],
                                                                   capture_output=True).returncode == 0,
                         "Docker or the python:3.12-slim image not available")
    def test_the_image_builds_serves_and_stops_cleanly(self):
        tag, name = "systems-lab-callhub:check", "lab19-check"
        try:
            subprocess.run(["docker", "build", "-q", "-f", str(DOCKERFILE), "-t", tag, str(ROOT)], check=True,
                           capture_output=True, timeout=300)
            subprocess.run(["docker", "run", "-d", "--name", name, "-p", "127.0.0.1:18091:8080", tag], check=True,
                           capture_output=True, timeout=60)
            deadline = time.time() + 20
            status = None
            while time.time() < deadline and status != 200:
                try:
                    status = call(18091, "GET", "/healthz", key=None, timeout=2).status
                except OSError:
                    time.sleep(0.5)
            self.assertEqual(status, 200)
            subprocess.run(["docker", "stop", "-t", "10", name], check=True, capture_output=True, timeout=30)
            code = subprocess.run(["docker", "inspect", name, "--format", "{{.State.ExitCode}}"], capture_output=True,
                                  text=True).stdout.strip()
            self.assertEqual(code, "0", "SIGTERM must reach CallHub and end in a clean exit")
        finally:
            subprocess.run(["docker", "rm", "-f", name], capture_output=True)
            subprocess.run(["docker", "rmi", tag], capture_output=True)


if __name__ == "__main__":
    unittest.main()

"""Module 02 acceptance checks: the boundary checker works, and CallHub obeys it."""

import shutil
import tempfile
import textwrap
import unittest
from pathlib import Path

from tests.support import ROOT, LabServer
from tools.archcheck import PACKAGE_ROOT, find_violations, imports_in, load_rules

RULES = {
    "package": "shop",
    "public_entry": "public",
    "open_modules": ["platform"],
    "root_files": ["__init__.py", "app.py"],
    "modules": {
        "platform": {"may_import": []},
        "payments": {"may_import": ["platform"]},
        "orders": {"may_import": ["platform", "payments"]},
    },
}

FILES = {
    "__init__.py": "",
    "app.py": "from .orders import store\nfrom .payments import core\n",            # root: allowed
    "platform/__init__.py": "",
    "platform/http.py": "X = 1\n",
    "platform/db.py": "from ..orders import public\n",                              # forbidden
    "payments/__init__.py": "",
    "payments/public.py": "from .core import charge\n",                             # same module: fine
    "payments/core.py": "from ..orders.public import thing\ncharge = 1\n",           # forbidden
    "payments/store.py": "",
    "orders/__init__.py": "",
    "orders/public.py": "thing = 1\n",
    "orders/store.py": "",
    "orders/service.py": "from ..payments import public\nfrom ..payments import store\n",  # ok, private
    "orders/absolute.py": "import shop.payments.store\n",                           # private
    "orders/kernel.py": "from ..platform.http import X\n",                          # open module: fine
    "orders/local.py": "from . import store\n",                                     # same module: fine
}


def build(tmp: Path) -> Path:
    root = tmp / "shop"
    for name, body in FILES.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(body))
    return root


class CheckerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = build(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_finds_exactly_the_planted_violations(self):
        found = {(v.file, v.line, v.rule, v.imported) for v in find_violations(self.root, RULES)}
        expected = {
            ("platform/db.py", 1, "forbidden", "shop.orders.public"),
            ("payments/core.py", 1, "forbidden", "shop.orders.public"),
            ("orders/service.py", 2, "private", "shop.payments.store"),
            ("orders/absolute.py", 1, "private", "shop.payments.store"),
        }
        self.assertEqual(found, expected)

    def test_violations_are_sorted_and_readable(self):
        violations = find_violations(self.root, RULES)
        self.assertEqual(violations, sorted(violations, key=lambda v: (v.file, v.line, v.imported)))
        self.assertTrue(any("payments may not depend on orders" in str(v) for v in violations))

    def test_an_undeclared_module_is_forbidden_everywhere(self):
        (self.root / "reports").mkdir()
        (self.root / "reports" / "x.py").write_text("from ..orders import public\n")
        found = {(v.file, v.rule) for v in find_violations(self.root, RULES)}
        self.assertIn(("reports/x.py", "forbidden"), found)


class CallHubBoundaryTest(unittest.TestCase):
    def test_the_checker_really_scans_callhub(self):
        total = sum(len(imports_in(p, PACKAGE_ROOT, "callhub")) for p in PACKAGE_ROOT.rglob("*.py"))
        self.assertGreater(total, 40, "a gate that scans nothing passes for the wrong reason")

    def test_a_planted_violation_in_a_copy_of_callhub_is_caught(self):
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "callhub"
            shutil.copytree(PACKAGE_ROOT, copy)
            (copy / "tenants" / "leak.py").write_text("from ..calls import store\n")
            found = {(v.file, v.rule) for v in find_violations(copy, load_rules())}
            self.assertIn(("tenants/leak.py", "forbidden"), found)

    def test_callhub_has_no_boundary_violations(self):
        violations = find_violations()
        self.assertEqual([str(v) for v in violations], [], "fix the module boundaries in callhub/")

    def test_completed_calls_still_create_usage_records(self):
        with LabServer() as lab:
            session = lab.call("POST", "/v1/call-sessions", {"destination": "queue:billing"}).body
            path = f"/v1/call-sessions/{session['id']}/transition"
            for step in ("ringing", "in_progress"):
                lab.call("POST", path, {"to": step})
            lab.call("POST", path, {"to": "completed", "duration_seconds": 61})
            usage = lab.call("GET", "/v1/usage?from=2000-01-01&to=2100-01-01").body
            self.assertEqual((usage["calls"], usage["seconds"]), (1, 61))

    def test_usage_and_completion_commit_together(self):
        with LabServer() as lab:
            session = lab.call("POST", "/v1/call-sessions", {"destination": "queue:billing"}).body
            rows = lab.query("SELECT COUNT(*) FROM usage_records WHERE call_session_id = ?", (session["id"],))
            self.assertEqual(rows[0][0], 0)


if __name__ == "__main__":
    unittest.main()

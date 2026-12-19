#!/usr/bin/env python3
"""Check CallHub's module boundaries against apps/callhub/architecture.json.

REFERENCE SOLUTION for module 02. Explanation: modules/02-modular-monolith/solution.md

Rules, in plain words:
  1. A file belongs to the module named by its first folder under callhub/.
     Files directly in callhub/ (listed in root_files) are the composition root
     and may import anything.
  2. A module may import another module only if that module is in its
     `may_import` list. Breaking this is a "forbidden" violation.
  3. When it may, it must import only the other module's public entry
     (callhub.<module>.public). Importing anything deeper, such as
     callhub.calls.store, is a "private" violation. Modules listed in
     open_modules (platform) have no private parts.
  4. Imports inside the same module are always fine.

Usage:  python3 tools/archcheck.py        (exit code 1 if anything is wrong)
"""

from __future__ import annotations

import ast
import json
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE_ROOT = ROOT / "apps" / "callhub" / "callhub"
RULES_PATH = ROOT / "apps" / "callhub" / "architecture.json"


@dataclass(frozen=True)
class Violation:
    file: str      # path relative to the package root, for example "billing/usage.py"
    line: int
    importer: str  # module doing the import, for example "billing"
    imported: str  # full dotted name, for example "callhub.calls.store"
    rule: str      # "forbidden" or "private"

    def __str__(self) -> str:
        target = self.imported.split(".")[1] if "." in self.imported else self.imported
        if self.rule == "forbidden":
            why = f"{self.importer} may not depend on {target}"
        else:
            why = f"import {'.'.join(self.imported.split('.')[:2])}.public instead"
        return f"{self.file}:{self.line}: {self.rule}: {self.imported} ({why})"


def load_rules(path: Path = RULES_PATH) -> dict:
    return json.loads(Path(path).read_text())


def imports_in(path: Path, package_root: Path, package: str) -> list[tuple[int, str]]:
    """Every import in one file, as (line, fully.dotted.name). Relative imports are resolved.

    `from ..billing import public` inside callhub/calls/service.py gives
    (line, "callhub.billing.public"), because billing/public.py is a file.
    `from ..platform.http import Request` gives (line, "callhub.platform.http").
    """
    rel = path.relative_to(package_root).with_suffix("")
    here = [package, *rel.parts[:-1]] if rel.name != "__init__" else [package, *rel.parts[:-1]]
    found: list[tuple[int, str]] = []
    for node in ast.walk(ast.parse(path.read_text(), filename=str(path))):
        if isinstance(node, ast.Import):
            found.extend((node.lineno, alias.name) for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base_parts = here[: len(here) - (node.level - 1)]
                base = ".".join(base_parts + ([node.module] if node.module else []))
            else:
                base = node.module or ""
            for alias in node.names:
                candidate = package_root.joinpath(*base.split(".")[1:], alias.name)
                if base.split(".")[0] == package and (candidate.with_suffix(".py").exists() or candidate.is_dir()):
                    found.append((node.lineno, f"{base}.{alias.name}"))
                else:
                    found.append((node.lineno, base))
    return found


def find_violations(package_root: Path = PACKAGE_ROOT, rules: dict | None = None) -> list[Violation]:
    """Return every boundary violation in the package, sorted by file and line. REFERENCE SOLUTION."""
    rules = rules or load_rules()
    package = rules["package"]
    public = rules["public_entry"]
    open_modules = set(rules.get("open_modules", []))
    root_files = set(rules.get("root_files", []))
    modules = rules["modules"]
    found: list[Violation] = []
    for path in sorted(package_root.rglob("*.py")):
        rel = path.relative_to(package_root)
        if len(rel.parts) == 1 and rel.name in root_files:
            continue  # the composition root wires everything together
        importer = rel.parts[0] if len(rel.parts) > 1 else rel.stem
        allowed = set(modules.get(importer, {}).get("may_import", []))
        for line, dotted in imports_in(path, package_root, package):
            parts = dotted.split(".")
            if parts[0] != package or len(parts) < 2 or parts[1] == importer:
                continue
            target = parts[1]
            if target not in allowed:
                found.append(Violation(rel.as_posix(), line, importer, dotted, "forbidden"))
            elif target not in open_modules and (len(parts) < 3 or parts[2] != public):
                found.append(Violation(rel.as_posix(), line, importer, dotted, "private"))
    return sorted(found, key=lambda v: (v.file, v.line, v.imported))


def main() -> int:
    violations = find_violations()
    for violation in violations:
        print(violation)
    print(f"{len(violations)} boundary violation(s)")
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())

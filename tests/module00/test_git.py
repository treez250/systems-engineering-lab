"""Module 0 acceptance checks: your notes are committed, and nothing that should stay local is tracked."""

import subprocess
import unittest

from tests.support import ROOT


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


@unittest.skipIf(git("rev-parse", "--git-dir").returncode != 0, "not a git repository")
class GitTest(unittest.TestCase):
    def test_notes_are_committed(self):
        tracked = git("ls-files", "results/00-git.md").stdout.strip()
        self.assertEqual(tracked, "results/00-git.md", "write results/00-git.md, then git add and git commit it")
        self.assertEqual(git("status", "--porcelain", "results/00-git.md").stdout.strip(), "",
                         "results/00-git.md has changes that are not committed yet")

    def test_nothing_local_or_secret_is_tracked(self):
        tracked = git("ls-files").stdout.splitlines()
        bad = [f for f in tracked if f.startswith("var/") or f.endswith((".env", ".db", ".pem", ".key")) or "/.env" in f]
        self.assertEqual(bad, [], "these must not be in Git; see .gitignore")


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""Add time labels and Git steps to one module's pages. Safe to run twice.

Usage:  python3 tools/finalize_lab.py 13 "five kinds of database" "labs/13-databases/stores.py, results/13-databases.md"
Times come from modules/times.json.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import timing  # noqa: E402


def finalize(key: str, title: str, files: str) -> None:
    entry = timing.load()[key]
    folder = next((ROOT / "modules").glob(f"{key}-*"))
    n, stages = int(key), entry["stages"]
    lab = (folder / "lab.md").read_text()
    if "## Before you start" not in lab:
        lab = re.sub(r"^## Stage (\d+)\. (.+?)$", lambda m: f"## Stage {m.group(1)}. {m.group(2)} ({timing.fmt(stages[int(m.group(1)) - 1])})",
                     lab, flags=re.M)
        branch = f"module-{key}-{folder.name.split('-', 1)[1]}"
        lab = lab.replace("## Stage 1.", (
            f"## Before you start (2 min)\n\nStart a branch for this module. New to Git? Do [Module 0](../00-git/README.md) first.\n\n"
            f"```bash\ngit switch main\ngit pull\ngit switch -c {branch}\n```\n\n## Stage 1."), 1)
        save = (f"## Stage {len(stages)}. Save it to Git ({timing.fmt(stages[-1])})\n\n"
                f"```bash\n./lab check {key}\ngit status\ngit add -A\ngit status\n"
                f"git commit -m \"Module {n}: {title}\"\ngit push -u origin {branch}\ngh pr create --fill --base main\n```\n\n"
                f"The second `git status` should list your work ({files}) and nothing from `var/`. "
                f"If something does not belong, take it out with `git restore --staged <file>` before you commit.\n\n"
                f"Open the pull request page (`gh pr view --web`) and read \"Files changed\" as a reviewer would. "
                f"Merge it after the challenge, or now if you skip the challenge (the commands are at the end of the challenge).\n\n"
                f"- [ ] My work is committed, pushed, and has an open pull request\n\n")
        lab = lab.replace("## Challenge", save + "## Challenge", 1)
        lab = re.sub(r"^## Challenge(.*)$", lambda m: f"## Challenge{m.group(1)} ({timing.fmt(entry['challenge'])})", lab, count=1, flags=re.M)
        lab = lab.replace("Next: [review](review.md).", (
            f"When the challenge passes, save it to the same pull request, then merge:\n\n"
            f"```bash\n./lab check {key}\ngit add -A\ngit status\ngit commit -m \"Module {n} challenge\"\ngit push\n"
            f"gh pr merge --merge --delete-branch\ngit switch main\ngit pull\n```\n\nNext: [review](review.md)."))
        total = timing.total(entry)
        summary = (f"**Time: {timing.about(total)} in all.** Study guide {timing.fmt(entry['study'])}, lab {timing.fmt(sum(stages))}, "
                   f"challenge {timing.fmt(entry['challenge'])}, review {timing.fmt(entry['review'])}. Each stage below shows its own time.\n\n")
        first = lab.index("\n## ")
        lab = lab[:first + 1] + summary + lab[first + 1:]
        (folder / "lab.md").write_text(lab)
    readme = (folder / "README.md").read_text()
    total = timing.total(entry)
    new_time = (f"Time: {timing.about(total)} in all (study guide {timing.fmt(entry['study'])}, lab {timing.fmt(sum(stages))}, "
                f"challenge {timing.fmt(entry['challenge'])}, review {timing.fmt(entry['review'])}).")
    readme = re.sub(r"^Time: (?:about [^(]*in all \([^)]*\)\.|[^.]*hours?\.)", new_time, readme, count=1, flags=re.M)
    (folder / "README.md").write_text(readme)
    review = (folder / "review.md").read_text()
    review = re.sub(r"^# (Module \d+ review)$", lambda m: f"# {m.group(1)} ({timing.fmt(entry['review'])})", review, count=1, flags=re.M)
    (folder / "review.md").write_text(review)


if __name__ == "__main__":
    finalize(sys.argv[1], sys.argv[2], sys.argv[3])
    print("finalized module", sys.argv[1])

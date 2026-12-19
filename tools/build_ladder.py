"""Build the rep ladder guides from modules/ladder.json.

Writes modules/LADDER.md, a warmup.md for every module, and one "Warm-up first" line under the
Time line of every lab.md. Guides only: nothing here writes or changes any code you build.

Run:  python3 tools/build_ladder.py     (then ./lab workshop to refresh the website)
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import timing  # noqa: E402

DATA = json.loads((ROOT / "modules" / "ladder.json").read_text())["reps"]
TIMES = timing.load()
SLUGS = {p.name[:2]: p.name for p in sorted((ROOT / "modules").iterdir()) if p.is_dir() and p.name[:2].isdigit()}
KEYS = sorted(SLUGS)
VENV_MODULES = {"16", "17"}  # their tests need pymongo or redis from ./lab venv


def core_tests(key: str) -> list[str]:
    """The module's test classes, minus the challenge ones (those are not part of a rep)."""
    names = []
    for f in sorted((ROOT / "tests" / f"module{key}").glob("test_*.py")):
        if "challenge" in f.name:
            continue
        mod = ".".join(f.relative_to(ROOT).with_suffix("").parts)
        names += [f"{mod}.{c}" for c in re.findall(r"^class (\w+)\(unittest\.TestCase\)", f.read_text(), re.M)
                  if "Challenge" not in c]
    return names


def test_command(key: str) -> str:
    python = "var/venv/bin/python" if key in VENV_MODULES else "python3"
    return f"PYTHONPATH=apps/callhub {python} -m unittest " + " ".join(core_tests(key))


def warmup_minutes(n: int) -> int:
    return sum(DATA[KEYS[k]]["min"] for k in range(n))


def lab_link(key: str) -> str:
    return f"../{SLUGS[key]}/lab.md"


def rep_card(key: str, round_no: int | None, here: str) -> str:
    """One rep, play by play. round_no picks the twist; None lists all three (for LADDER.md)."""
    r = DATA[key]
    link = lab_link(key) if here == "module" else f"{SLUGS[key]}/lab.md"
    lines = [f"### Rep {int(key)}: {r['title']} (target {timing.fmt(r['min'])})", ""]
    if round_no is None:
        lines += ["Twists, one per round, in this order:", ""]
        lines += [f"{i + 1}. {t}" for i, t in enumerate(r["twists"])] + [""]
    else:
        twist = r["twists"][(round_no - 1) % len(r["twists"])]
        lines += [f"> [!NOTE]", f"> **Twist for this round (repeat {round_no} of this module):** {twist}", ""]
    lines += ["Files you will change: " + ", ".join(f"`{f}`" for f in r["files"]) + ".", ""]
    if r.get("needs"):
        lines += [f"Needs: {r['needs']}", ""]
    step = 1
    lines += [f"{step}. Start a timer.{' Then get the database ready:' if r.get('setup') else ''}"]
    if r.get("setup"):
        lines += ["", "   ```bash"] + [f"   {c}" for c in r["setup"]] + ["   ```", ""]
    lines += [f"{step + 1}. Run the checks once and watch them fail, so you know what they test:", "",
              "   ```bash", f"   {test_command(key)}", "   ```", ""]
    step += 2
    for s in r["steps"]:
        lines.append(f"{step}. {s}")
        step += 1
    lines += [f"{step}. Run the checks again. Every test must say `ok`, and the last line must be exactly `OK`. `OK (skipped=...)` is not a pass: it means a database is not running. A failure message names the rule you missed.", "",
              "   ```bash", f"   {test_command(key)}", "   ```", "",
              f"{step + 1}. Stop the timer. Say your answer out loud: **{r['why']}**", "",
              "   <details>", "   <summary>Then check it</summary>", "", f"   {r['answer']}", "", "   </details>", "",
              f"{step + 2}. Save the rep:", "",
              "   ```bash", "   git add -A", f"   git commit -m \"Rep {key}\"", "   ```", "",
              f"Stuck for twice the target time? Open [the module {int(key)} lab]({link}), finish from its build stage, "
              f"and put this rep on your redo list for the end of the round.", ""]
    if round_no is not None:
        lines += [f"- [ ] Rep {int(key)} done", ""]
    return "\n".join(lines)


def warmup_doc(n: int) -> str:
    key = KEYS[n]
    title = f"# Module {int(key)} warm-up"
    if n == 0:
        return (f"{title}\n\nModule 0 is the first rung of the [rep ladder](../LADDER.md). There is nothing to warm up yet.\n\n"
                "Before every later module you will rebuild all the earlier ones from memory, starting with this one. "
                "Make sure the `course-start` tag exists before you begin:\n\n```bash\ngit tag --list course-start\n```\n\n"
                "If it prints nothing (for example in a fresh clone), run `git fetch --tags`.\n")
    total = warmup_minutes(n)
    first, last = KEYS[0], KEYS[n - 1]
    rows = "\n".join(f"| {int(KEYS[k])} | {DATA[KEYS[k]]['title']} | {timing.fmt(DATA[KEYS[k]]['min'])} | {n - k} |"
                     for k in range(n))
    stops = sorted({"04", "16", "17"} & set(KEYS[:n]))
    compose = {"04": "labs/04-postgres", "16": "labs/16-documents", "17": "labs/17-cache-queue"}
    down = "\n".join(f"docker compose -f {compose[k]}/docker-compose.yml down" for k in stops)
    parts = [
        f"{title}: rebuild module {int(first)} first" if n == 1 else f"{title}: rebuild modules {int(first)} to {int(last)} first",
        "",
        f"**Time: about {timing.fmt(total)}.** {n} rep{'s' if n > 1 else ''}, then module {int(key)}'s lab.",
        "",
        f"Before this module you rebuild every earlier module from the untouched starter code, from memory, in order. "
        f"Each rep has a twist that changes every round, so you cannot replay the same keystrokes: you have to work it out. "
        f"The whole system is explained in [the rep ladder](../LADDER.md).",
        "",
        "Three rules:",
        "",
        "1. Do not look at your earlier code or the solutions while you rebuild.",
        "2. Every rep ends with its checks passing, your answer said out loud, and a commit.",
        "3. Stuck for twice the target time: open that module's lab, finish, and redo the rep at the end of the round.",
        "",
        "## Step 1. Save where you are (1 min)",
        "",
        "```bash",
        "git status",
        "```",
        "",
        "If it lists changes, keep them safe before you switch branches:",
        "",
        "```bash",
        f"git stash push -u -m \"before warm-up {key}\"",
        "```",
        "",
        "## Step 2. Start a throwaway branch from the untouched course (1 min)",
        "",
        "```bash",
        f"git switch -c warmup-{key} course-start",
        "git log --oneline -1",
        "```",
        "",
        "Every earlier module is unsolved again on this branch. Your real work on `main` is untouched.",
        "",
        "## Step 3. The reps, in order",
        "",
        "| Rep | Module | Target | Repeat number |",
        "|---|---|---|---|",
        rows,
        "",
    ]
    for k in range(n):
        parts.append(rep_card(KEYS[k], n - k, "module"))
    parts += [
        "## Step 4. Throw the warm-up away (2 min)",
        "",
        "```bash",
        "git switch main",
        f"git branch -D warmup-{key}",
        "git stash list",
        "```",
        "",
        f"If `git stash list` shows \"before warm-up {key}\", bring your changes back with `git stash pop`.",
        "",
    ]
    if down:
        parts += ["Stop the databases the reps started, unless this module needs them:", "", "```bash", down, "```", ""]
    parts += [
        "Write down your total time. It should fall every round.",
        "",
        "- [ ] Warm-up done, branch deleted, back on `main`",
        "",
        f"## Step 5. Start module {int(key)}",
        "",
        f"Open [the lab](lab.md) and begin at \"Before you start\".",
        "",
    ]
    return "\n".join(parts)


def ladder_doc() -> str:
    labs = sum(timing.total(TIMES[k]) for k in KEYS)
    warm = sum(warmup_minutes(n) for n in range(len(KEYS)))
    rows = "\n".join(f"| {int(k)} | {DATA[k]['title']} | {timing.fmt(DATA[k]['min'])} | {timing.fmt(warmup_minutes(n)) if n else 'none'} |"
                     for n, k in enumerate(KEYS))
    cards = "\n".join(rep_card(k, None, "ladder") for k in KEYS)
    return f"""# The rep ladder

Start at the beginning. Finish module 0. Before module 1, redo module 0. Before module 2, redo modules 0 and 1. Before module 3, redo 0, 1 and 2. And so on: before every module you rebuild every earlier one, from the untouched starter code, from memory.

A rep is not a replay. It tells you what to build and in what order, never the code, and it adds a **twist that changes every round**: build it in a different order, predict a number first, explain a line before you write it. You cannot pass a rep by remembering keystrokes. You pass it by understanding the module.

## What it costs

The course is {timing.fmt(labs)} of modules. The warm-ups add {timing.fmt(warm)}, about {timing.fmt(labs + warm)} in all. Reps get faster every round, so your real total will be lower. Each module's **Warm-up** tab gives that round's time.

| Module | Rep | Target per rep | Warm-up before this module |
|---|---|---|---|
{rows}

## How a warm-up runs

Every module's Warm-up tab walks you through it. In short:

1. Save where you are: `git status`, and `git stash` if anything is uncommitted.
2. Start a throwaway branch from the untouched course: `git switch -c warmup-NN course-start`.
3. Do each rep in order: start a timer, build, run its checks, say the answer out loud, commit.
4. Throw the branch away: `git switch main`, `git branch -D warmup-NN`.
5. Start the new module.

The checks in a rep run only the module's core tests. Challenges are not part of the ladder.

## The course-start tag

`course-start` marks the course exactly as published, before anyone solved anything. Check it exists:

```bash
git tag --list course-start
git log --oneline -1 course-start
```

In a fresh clone, run `git fetch --tags` first. Never move this tag yourself.

## Databases

Reps 4, 16 and 17 need Docker. Rep 4 reloads its own data every time, so each rep starts clean. Reps 16 and 17 need the lab Python from `./lab venv`; it lives in `var/`, which Git ignores, so it survives switching branches. Do not run `./lab reset` during a warm-up: it deletes `var/`, including that Python.

## Every rep, with all three twists

{cards}"""


def mark_lab(n: int) -> None:
    key = KEYS[n]
    path = ROOT / "modules" / SLUGS[key] / "lab.md"
    text = path.read_text()
    text = re.sub(r"\n\*\*Warm-up first:\*\*[^\n]*\n", "\n", text)
    if n == 0:
        line = "**Warm-up first:** none. This is the first rung of [the rep ladder](../LADDER.md)."
    else:
        which = f"module {int(KEYS[0])}" if n == 1 else f"modules {int(KEYS[0])} to {int(KEYS[n - 1])}"
        line = (f"**Warm-up first:** about {timing.fmt(warmup_minutes(n))}. Rebuild {which} "
                f"from memory before you start: follow [the warm-up](warmup.md).")
    text = re.sub(r"(\n\*\*Time: [^\n]*\n)", lambda m: m.group(1) + "\n" + line + "\n", text, count=1)
    path.write_text(text)


def main() -> int:
    missing = [k for k in KEYS if k not in DATA]
    if missing:
        print(f"ladder.json has no rep for module(s): {', '.join(missing)}")
        return 1
    for k in KEYS:
        if not core_tests(k):
            print(f"module {k}: no core test classes found")
            return 1
    (ROOT / "modules" / "LADDER.md").write_text(ladder_doc())
    for n, k in enumerate(KEYS):
        (ROOT / "modules" / SLUGS[k] / "warmup.md").write_text(warmup_doc(n))
        mark_lab(n)
    labs = sum(timing.total(TIMES[k]) for k in KEYS)
    warm = sum(warmup_minutes(n) for n in range(len(KEYS)))
    print(f"wrote modules/LADDER.md and {len(KEYS)} warmup.md files")
    print(f"course {timing.fmt(labs)} + warm-ups {timing.fmt(warm)} = {timing.fmt(labs + warm)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

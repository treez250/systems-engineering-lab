#!/usr/bin/env python3
"""Draw the workshop's architecture diagrams as SVG files. Standard library only.

Each diagram is a short list of boxes, stores, groups and arrows on a 760-pixel-wide canvas.
Run:  python3 tools/diagrams.py      (writes modules/*/diagram.svg and docs/architecture/callhub.svg)
"""

from __future__ import annotations

from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

STYLE = """
.dg-bg{fill:#ffffff;stroke:#dde3f0}.dg-t{font:600 13px system-ui,-apple-system,'Segoe UI',sans-serif;fill:#0b1f4b}
.dg-s{font:12px system-ui,-apple-system,'Segoe UI',sans-serif;fill:#4a5573}.dg-g{font:600 12px system-ui,sans-serif;fill:#4a5573}
.dg-box{fill:#fff;stroke:#0b1f4b;stroke-width:1.5}.dg-ext{fill:#f4f6fb;stroke:#4a5573;stroke-width:1.2;stroke-dasharray:5 4}
.dg-hot{fill:#fff0f5;stroke:#e0115f;stroke-width:2}.dg-grp{fill:#f4f6fb;stroke:#c9d1e6;stroke-width:1}
.dg-line{stroke:#0b1f4b;stroke-width:1.5;fill:none}.dg-bad{stroke:#e0115f;stroke-width:1.8;fill:none;stroke-dasharray:6 4}
.dg-soft{stroke:#7c88a8;stroke-width:1.3;fill:none;stroke-dasharray:4 4}.dg-ah{fill:#0b1f4b}.dg-ahb{fill:#e0115f}.dg-ahs{fill:#7c88a8}
.dg-l{font:12px system-ui,sans-serif;fill:#0b1f4b}.dg-lb{font:600 12px system-ui,sans-serif;fill:#e0115f}
.dg-bar{fill:#0b1f4b}.dg-bar2{fill:#5b6f9e}.dg-bar3{fill:#a9b6d6}.dg-barhot{fill:#e0115f}
@media (prefers-color-scheme:dark){.dg-bg{fill:#0a1430;stroke:#1d2a52}.dg-t,.dg-l{fill:#e7ebf5}.dg-s,.dg-g{fill:#a9b4cf}.dg-box{fill:#101c3d;stroke:#9fb2e8}
.dg-ext{fill:#0c1530;stroke:#7d8bb0}.dg-hot{fill:#2a0f22;stroke:#ff4f8b}.dg-grp{fill:#0c1530;stroke:#26345e}
.dg-line{stroke:#9fb2e8}.dg-ah{fill:#9fb2e8}.dg-bad{stroke:#ff4f8b}.dg-ahb{fill:#ff4f8b}.dg-lb{fill:#ff4f8b}
.dg-bar{fill:#9fb2e8}.dg-bar2{fill:#6d7fb0}.dg-bar3{fill:#3d4c78}.dg-barhot{fill:#ff4f8b}}
"""


WARNINGS: list[str] = []


def text_width(value: str, bold: bool) -> float:
    """A cautious estimate of rendered width in pixels (13px bold titles, 12px text)."""
    return len(value) * (7.6 if bold else 6.7)


class Diagram:
    def __init__(self, height: int, title: str):
        self.height = height
        self.title = title
        self.parts: list[str] = []
        self.boxes: dict[str, tuple[float, float, float, float]] = {}

    def check(self, value: str, room: float, bold: bool, where: str) -> None:
        if text_width(value, bold) > room:
            WARNINGS.append(f"{self.title[:40]}: {where} {value!r} needs {text_width(value, bold):.0f}px, has {room:.0f}px")

    def group(self, x, y, w, h, label):
        self.parts.append(f'<rect class="dg-grp" x="{x}" y="{y}" width="{w}" height="{h}" rx="12"/>'
                          f'<text class="dg-g" x="{x + 12}" y="{y + 20}">{escape(label)}</text>')

    def box(self, key, x, y, w, h, title, sub="", kind="box"):
        self.boxes[key] = (x, y, w, h)
        cls = {"box": "dg-box", "ext": "dg-ext", "hot": "dg-hot"}[kind]
        self.parts.append(f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="8"/>')
        self._label(x, y, w, h, title, sub)

    def store(self, key, x, y, w, h, title, sub="", kind="box"):
        self.boxes[key] = (x, y, w, h)
        cls = "dg-hot" if kind == "hot" else "dg-box"
        e = 7
        self.parts.append(
            f'<path class="{cls}" d="M{x},{y + e} a{w / 2},{e} 0 0,0 {w},0 a{w / 2},{e} 0 0,0 {-w},0 v{h - 2 * e} '
            f'a{w / 2},{e} 0 0,0 {w},0 v{-(h - 2 * e)}"/>')
        self._label(x, y + 4, w, h, title, sub)

    def _label(self, x, y, w, h, title, sub):
        self.check(title, w - 10, True, "box title")
        if sub:
            self.check(sub, w - 10, False, "box text")
        cy = y + h / 2 + (0 if sub else 4)
        if sub:
            self.parts.append(f'<text class="dg-t" x="{x + w / 2}" y="{cy - 3}" text-anchor="middle">{escape(title)}</text>'
                              f'<text class="dg-s" x="{x + w / 2}" y="{cy + 13}" text-anchor="middle">{escape(sub)}</text>')
        else:
            self.parts.append(f'<text class="dg-t" x="{x + w / 2}" y="{cy}" text-anchor="middle">{escape(title)}</text>')

    def _anchor(self, key, side):
        x, y, w, h = self.boxes[key]
        return {"l": (x, y + h / 2), "r": (x + w, y + h / 2), "t": (x + w / 2, y), "b": (x + w / 2, y + h)}[side]

    def arrow(self, a, b, label="", style="line", sides=("r", "l"), via=None, label_at=0.5, label_dy=-6, label_xy=None):
        x1, y1 = self._anchor(a, sides[0]) if isinstance(a, str) else a
        x2, y2 = self._anchor(b, sides[1]) if isinstance(b, str) else b
        points = [(x1, y1), *(via or []), (x2, y2)]
        cls = {"line": "dg-line", "bad": "dg-bad", "soft": "dg-soft"}[style]
        head = {"line": "ah", "bad": "ahb", "soft": "ahs"}[style]
        d = "M" + " L".join(f"{px},{py}" for px, py in points)
        self.parts.append(f'<path class="{cls}" d="{d}" marker-end="url(#{head})"/>')
        if label:
            (sx, sy), (ex, ey) = points[0], points[-1]
            if via:
                (sx, sy), (ex, ey) = points[len(points) // 2 - 1], points[len(points) // 2]
            lx, ly = sx + (ex - sx) * label_at, sy + (ey - sy) * label_at + label_dy
            if label_xy:
                lx, ly = label_xy
            tcls = "dg-lb" if style == "bad" else "dg-l"
            self.parts.append(f'<text class="{tcls}" x="{lx}" y="{ly}" text-anchor="middle">{escape(label)}</text>')

    def text(self, x, y, value, cls="dg-s", anchor="start"):
        start = x - (text_width(value, cls in ("dg-t", "dg-g", "dg-lb")) if anchor == "end" else 0)
        if start + text_width(value, cls in ("dg-t", "dg-g", "dg-lb")) > 752 or start < 4:
            WARNINGS.append(f"{self.title[:40]}: text runs off the canvas: {value[:50]!r}")
        self.parts.append(f'<text class="{cls}" x="{x}" y="{y}" text-anchor="{anchor}">{escape(value)}</text>')

    def bar(self, x, y, w, h, cls="dg-bar"):
        self.parts.append(f'<rect class="{cls}" x="{x:.1f}" y="{y}" width="{max(w, 0.5):.1f}" height="{h}" rx="3"/>')

    def svg(self) -> str:
        markers = "".join(
            f'<marker id="{name}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
            f'<path class="dg-{name}" d="M0,0 L10,5 L0,10 z"/></marker>' for name in ("ah", "ahb", "ahs"))
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 {self.height}" width="760" height="{self.height}" '
                f'role="img" aria-label="{escape(self.title)}"><title>{escape(self.title)}</title>'
                f'<style>{STYLE}</style><defs>{markers}</defs>'
                f'<rect class="dg-bg" x="0.5" y="0.5" width="759" height="{self.height - 1}" rx="14"/>'
                + "".join(self.parts) + "</svg>\n")


def overview() -> Diagram:
    d = Diagram(320, "CallHub: the system you build and break in this workshop")
    d.box("client", 10, 44, 125, 56, "Customer app", "API key + HTTPS", "ext")
    d.group(165, 14, 420, 296, "CallHub process (one deployable)")
    d.box("api", 185, 44, 380, 50, "HTTP API", "auth, validation, idempotency, versions")
    for k, x, w, t in (("tenants", 185, 85, "tenants"), ("calls", 280, 70, "calls"), ("billing", 360, 80, "billing"), ("notif", 450, 115, "notifications")):
        d.box(k, x, 110, w, 42, t)
    d.store("db", 185, 176, 150, 92, "SQLite", "WAL mode, one file")
    d.box("dialer", 375, 170, 190, 48, "Dialer worker", "timeout, retry, breaker")
    d.box("hooks", 375, 236, 190, 48, "Webhook worker", "backoff, jitter, give up")
    d.box("config", 615, 44, 135, 50, "routing.json", "hot reload", "ext")
    d.box("carrier", 615, 170, 135, 48, "Carrier", "places calls", "ext")
    d.box("receiver", 615, 236, 135, 48, "Receiver", "customer webhook", "ext")
    d.arrow("client", "api")
    d.arrow("config", "api", "", "soft", ("l", "r"))
    d.arrow("dialer", "carrier")
    d.arrow("hooks", "receiver")
    d.arrow("dialer", "db", "", sides=("l", "r"))
    d.arrow("hooks", "db", "", sides=("l", "r"))
    return d


def m01() -> Diagram:
    d = Diagram(330, "Idempotency keys: one operation per key, even when the response is lost")
    d.box("client", 10, 40, 140, 60, "Client", "Idempotency-Key: k1", "ext")
    d.box("api", 200, 40, 150, 60, "POST handler", "fingerprint the body")
    d.store("keys", 420, 20, 160, 64, "idempotency_keys", "phase 1: claim k1")
    d.group(380, 110, 370, 120, "Phase 2: ONE transaction")
    d.store("calls", 400, 142, 160, 64, "calls + events", "the real work", "hot")
    d.box("save", 580, 148, 150, 52, "save response", "status + body on k1", "hot")
    d.arrow("client", "api")
    d.arrow("api", "keys", "", sides=("r", "l"), via=[(385, 70), (385, 52)])
    d.arrow("api", "calls", "", sides=("b", "l"), via=[(275, 174)])
    d.arrow("calls", "save", "")
    d.box("retry", 10, 200, 160, 60, "Retry after timeout", "same key, same body", "ext")
    d.arrow("retry", "api", "", "bad", sides=("r", "b"), via=[(275, 230)])
    d.text(10, 290, "Same key, same body: replay the saved response (Idempotent-Replayed: true).")
    d.text(10, 312, "Same key, different body: 400. Still running: 409 with Retry-After. A crash in phase 2 leaves nothing.")
    return d


def m02() -> Diagram:
    d = Diagram(330, "Module boundaries: import only another module's public.py, in the allowed direction")
    d.group(10, 10, 740, 310, "callhub (one process, one deploy)")
    d.box("calls", 40, 50, 150, 54, "calls", "public.py")
    d.box("notif", 300, 50, 160, 54, "notifications", "public.py")
    d.box("tenants", 570, 50, 150, 54, "tenants", "public.py")
    d.box("billing", 40, 166, 150, 54, "billing", "public.py")
    d.box("routing", 300, 166, 160, 54, "routing", "public.py")
    d.box("analytics", 570, 166, 150, 54, "analytics", "your challenge", "hot")
    d.box("platform", 40, 266, 680, 40, "platform: db, http, event bus, ids, clock (depends on nothing)")
    d.arrow("calls", "notif", "allowed")
    d.arrow("notif", "tenants", "allowed")
    d.arrow((190, 98), "routing", "", sides=("r", "l"))
    d.arrow((95, 104), (95, 166), "", "bad")
    d.arrow((135, 166), (135, 104), "", "bad")
    d.text(40, 246, "starter: calls and billing import each other (a cycle). Fix it with the event bus.", "dg-lb")
    d.arrow("analytics", (645, 266), "events only", "soft", sides=("b", "t"), label_xy=(700, 248))
    return d


def m03() -> Diagram:
    d = Diagram(440, "Where the time goes: one HTTP request, and one translated voice turn")
    d.text(10, 22, "One GET /healthz on the starter: 649 us at the median, on the author's laptop", "dg-g")
    rows = [("open a SQLite connection", 400, "measured", "dg-barhot"), ("everything else in Python", 244, "by subtraction", "dg-bar2"),
            ("encode JSON", 3, "measured", "dg-bar"), ("read one row", 2, "measured", "dg-bar")]
    for i, (label, us, how, cls) in enumerate(rows):
        y = 34 + i * 24
        d.text(10, y + 14, label, "dg-l")
        d.bar(210, y, us / 400 * 420, 18, cls)
        d.text(210 + us / 400 * 420 + 8, y + 14, f"{us} us ({how})")
    d.text(10, 150, "Reusing connections took the median from 649 us to 106 us. The query was never the slow part.", "dg-s")
    d.text(10, 196, "One translated turn: illustrative assumptions, about 1.58 s at the median", "dg-g")
    stages = [("silence wait", 500, "dg-barhot"), ("uplink network", 40, "dg-bar3"), ("speech to text", 150, "dg-bar2"),
              ("translation", 120, "dg-bar2"), ("text to speech (sentence)", 600, "dg-barhot"), ("downlink network", 40, "dg-bar3"),
              ("jitter buffer", 60, "dg-bar3")]
    for i, (label, ms, cls) in enumerate(stages):
        y = 208 + i * 24
        d.text(10, y + 14, label, "dg-l")
        d.bar(210, y, ms / 600 * 460, 18, cls)
        d.text(210 + ms / 600 * 460 + 8, y + 14, f"{ms} ms")
    d.text(10, 398, "Streaming speech out (first audio, not the whole sentence) saves about 420 ms at the median.", "dg-s")
    d.text(10, 420, "Halving translation time saves about 70 ms. Fix the biggest wait, not the most interesting one.", "dg-s")
    return d


def m04() -> Diagram:
    d = Diagram(320, "Indexes: read a few pages instead of all of them, and pay on every write")
    d.store("heap", 20, 40, 290, 190, "call_sessions table", "500,000 rows in 5,648 pages")
    d.box("q1", 400, 30, 340, 50, "Q1: a tenant's latest 20 calls", "11.4 ms, 5,648 pages -> 0.09 ms, 25", "hot")
    d.box("ix1", 400, 100, 340, 44, "index (tenant_id, created_at, id)", "19 MB")
    d.box("ix2", 400, 156, 165, 44, "partial index", "active calls: 184 kB")
    d.box("ix3", 575, 156, 165, 44, "covering index", "INCLUDE (duration)")
    d.box("cost", 400, 218, 340, 48, "the price", "50,000 inserts: 301 ms -> 516 ms")
    d.arrow("q1", "ix1", "", sides=("b", "t"))
    d.arrow("ix1", "heap", "20 rows", sides=("l", "r"))
    d.text(20, 300, "OFFSET 100,000 still reads 100,502 pages with the index. Keyset pagination reads 23.", "dg-lb")
    return d


def m05() -> Diagram:
    d = Diagram(270, "From requests to a page: SLI, error budget, burn rate, alert")
    d.store("log", 10, 40, 140, 64, "access.jsonl", "every request")
    d.box("sli", 185, 44, 150, 56, "SLI", "good / total")
    d.box("budget", 370, 44, 165, 56, "Error budget", "(1 - SLO) x total")
    d.box("burn", 570, 44, 180, 56, "Burn rate", "bad share / (1 - SLO)")
    d.arrow("log", "sli")
    d.arrow("sli", "budget")
    d.arrow("budget", "burn")
    d.box("fast", 120, 160, 200, 60, "Page: fast burn", "1 h and 5 min over 14.4x", "hot")
    d.box("slow", 340, 160, 200, 60, "Page: slow burn", "6 h and 30 min over 6x", "hot")
    d.box("ticket", 560, 160, 190, 60, "Ticket: steady burn", "3 days and 6 h over 1x")
    d.arrow("burn", "fast", "", sides=("b", "t"), via=[(660, 130), (220, 130)])
    d.arrow("burn", "slow", "", sides=("b", "t"), via=[(660, 130), (440, 130)])
    d.arrow((660, 100), "ticket", "", sides=("b", "t"))
    d.text(10, 252, "Long window: it matters. Short window: it is still happening. Both must agree before anyone is paged.")
    return d


def m06() -> Diagram:
    d = Diagram(330, "Chaos experiments: break one dependency on purpose, measure, recover")
    d.box("runner", 10, 200, 140, 64, "experiment.py", "hypothesis, faults", "hot")
    d.group(190, 20, 330, 280, "CallHub (a child process)")
    d.box("api", 210, 50, 290, 50, "API", "stays fast: the dialer is async")
    d.box("dialer", 210, 130, 290, 56, "Dialer", "timeout, retry with jitter, breaker")
    d.box("hooks", 210, 214, 290, 56, "Webhook worker", "lease, backoff, give up after N")
    d.text(560, 100, "faults injected here", "dg-lb")
    d.box("carrier", 560, 130, 190, 56, "Fake carrier", "slow, 503, hang, lost")
    d.box("receiver", 560, 214, 190, 56, "Receiver", "down, slow, duplicates")
    d.arrow("dialer", "carrier")
    d.arrow("hooks", "receiver")
    d.arrow("runner", "api", "traffic", sides=("t", "l"), via=[(80, 75)], label_xy=(140, 68))
    d.arrow((150, 232), (190, 232), "", "bad")
    d.text(152, 222, "kill -9", "dg-lb")
    d.text(10, 320, "The dialer sends an Idempotency-Key, so a retry never rings twice. Webhooks arrive at least once.")
    return d


def m07() -> Diagram:
    d = Diagram(300, "A config change is a deploy: one regex took the API from 3 ms to 4 s")
    d.box("deploy", 10, 40, 150, 56, "deploy.py", "copies the new file")
    d.box("file", 200, 40, 160, 56, "routing.json v4", "partner-sip rule", "hot")
    d.box("table", 400, 40, 160, 56, "RoutingTable", "reloads within 1 s")
    d.box("api", 600, 40, 150, 56, "Every new call", "runs every rule")
    d.arrow("deploy", "file")
    d.arrow("file", "table")
    d.arrow("table", "api")
    d.box("validate", 200, 150, 380, 60, "validate.py (your fix)", "shape, compile, time each rule in a child process", "hot")
    d.arrow((280, 96), (280, 150), "", "soft")
    d.arrow((480, 150), (480, 96), "only good configs", label_xy=(560, 128))
    d.text(10, 250, "^sip:([a-z0-9]+\\.?)+@partner\\.example$ backtracks: one more character doubles the work.", "dg-lb")
    d.text(10, 272, "Requests per 5 s: 350 at p99 25 ms, then 16 at p99 3,981 ms. Rollback: back to normal within 5 s.")
    return d


def m08() -> Diagram:
    d = Diagram(215, "Expand and contract: change the shape of live data without stopping writes")
    steps = [("Expand", "add columns"), ("Dual write", "write both"), ("Backfill", "batches"),
             ("Verify", "count + hash"), ("Switch reads", "flag flip"), ("Contract", "stop old writes")]
    for i, (title, sub) in enumerate(steps):
        d.box(f"s{i}", 10 + i * 125, 70, 115, 60, title, sub, "hot" if i == 5 else "box")
        if i:
            d.arrow(f"s{i - 1}", f"s{i}")
    d.bar(10, 40, 615, 8, "dg-bar3")
    d.text(10, 30, "Rollback is one flag flip anywhere in here: the old column is still complete", "dg-s")
    d.bar(635, 40, 115, 8, "dg-barhot")
    d.text(750, 30, "then: forward only", "dg-lb", "end")
    d.text(10, 170, "Live writes keep going the whole time. Each backfill batch is one short transaction.")
    d.text(10, 192, "Every step is safe to repeat. A crash in the middle resumes from the last checkpoint.")
    return d


def m09() -> Diagram:
    d = Diagram(240, "Backpressure: a bounded queue turns overload into a fast 429")
    d.box("pub", 10, 40, 130, 60, "Publishers", "open loop", "ext")
    d.box("adm", 190, 40, 150, 60, "Admission", "full? reply 429", "hot")
    d.store("q", 380, 30, 130, 80, "Bounded queue", "max depth")
    d.box("w", 550, 40, 90, 60, "Workers", "x 8")
    d.box("sub", 670, 40, 80, 60, "50 subs", "", "ext")
    d.arrow("pub", "adm")
    d.arrow("adm", "q")
    d.arrow("q", "w")
    d.arrow("w", "sub")
    d.arrow("adm", "pub", "429 + Retry-After", "bad", sides=("b", "b"), via=[(265, 140), (75, 140)], label_xy=(170, 158))
    d.text(10, 200, "Little's Law: items waiting = arrival rate x time waiting. Pick the wait you promise, then the limit.")
    d.text(10, 222, "8 workers at about 6 ms per delivery = about 1,340 deliveries a second. That is the ceiling.")
    return d


def m10() -> Diagram:
    d = Diagram(260, "Backups you have proven: snapshot, manifest, restore, verify")
    d.store("db", 10, 60, 130, 70, "callhub.db", "live writes")
    d.box("backup", 180, 66, 140, 58, "backup.py", "online backup API")
    d.box("snap", 360, 40, 170, 50, "snapshot.db", "one instant, one file")
    d.box("man", 360, 100, 170, 50, "manifest.json", "sha256, row counts")
    d.box("restore", 570, 66, 180, 58, "restore.py", "sha256, integrity, rows", "hot")
    d.arrow("db", "backup")
    d.arrow("backup", "snap", "", sides=("r", "l"), via=[(340, 95), (340, 65)])
    d.arrow("backup", "man", "", sides=("r", "l"), via=[(340, 95), (340, 125)])
    d.arrow("snap", "restore", "", sides=("r", "l"), via=[(550, 65), (550, 95)])
    d.arrow("man", "restore", "", sides=("r", "l"), via=[(550, 125), (550, 95)])
    d.text(10, 190, "Recovery point: what you lose (writes after the last backup). Recovery time: how long the restore takes.")
    d.text(10, 212, "Both are numbers you measure in a drill, not numbers you hope for.")
    return d


def m11() -> Diagram:
    d = Diagram(250, "Monthly cost for the example assumptions: at this size, people cost more than machines")
    rows = [("Cloud", 7500, 7750, 15250), ("Dedicated", 15000, 5740, 20740), ("Owned", 22500, 5540, 28040)]
    scale = 560 / 28040
    for i, (name, people, other, total) in enumerate(rows):
        y = 24 + i * 58
        d.text(10, y + 24, name, "dg-t")
        d.bar(100, y + 6, people * scale - 2, 30, "dg-barhot")
        d.text(106, y + 26, f"people {people:,}", "dg-l")
        d.bar(100 + people * scale, y + 6, other * scale, 30, "dg-bar2")
        d.text(106 + people * scale, y + 26, f"other {other:,}", "dg-l")
        d.text(100 + total * scale + 8, y + 26, f"{total:,}", "dg-t")
    d.text(10, 208, "Illustrative numbers from labs/11-cost/assumptions.example.json, not market prices.")
    d.text(10, 230, "With these numbers, owning starts to pay at about 20,000 requests a second at peak.", "dg-lb")
    return d


def m12() -> Diagram:
    d = Diagram(330, "Two devices behind home routers: relay first, then a direct path punched through both NATs")
    d.box("coord", 280, 14, 200, 50, "Coordination server", "keys, addresses, rules")
    d.box("a", 10, 120, 120, 50, "Laptop A", "192.168.1.10")
    d.box("nata", 150, 120, 120, 50, "Home router A", "easy NAT", "ext")
    d.box("natb", 490, 120, 120, 50, "Router B", "easy NAT", "ext")
    d.box("b", 630, 120, 120, 50, "Phone B", "192.168.4.10")
    d.box("stun", 10, 220, 150, 50, "STUN servers", "what is my address?")
    d.box("relay", 300, 250, 160, 56, "Relay (DERP)", "works through any NAT", "hot")
    d.arrow("coord", "nata", "", "soft", sides=("b", "t"), via=[(330, 92), (210, 92)])
    d.arrow("coord", "natb", "", "soft", sides=("b", "t"), via=[(430, 92), (550, 92)])
    d.text(332, 88, "control plane", "dg-s")
    d.arrow("a", "nata")
    d.arrow("nata", "natb", "direct: both ping at once", "bad", label_xy=(380, 136))
    d.arrow("natb", "nata", "", "bad", sides=("l", "r"), via=[(380, 160)])
    d.arrow("b", "natb", "", sides=("l", "r"))
    d.arrow("nata", "relay", "", sides=("b", "l"), via=[(210, 278)])
    d.arrow("relay", "natb", "until direct works", sides=("r", "b"), via=[(550, 278)], label_xy=(560, 300))
    d.arrow("a", "stun", "", "soft", sides=("b", "t"))
    d.text(10, 322, "Easy + easy goes direct. Easy + hard and hard + hard stay on the relay: 14 ms slower here.")
    return d


def m13() -> Diagram:
    d = Diagram(330, "One source of truth; each derived store answers one kind of question")
    d.store("pg", 290, 20, 180, 80, "PostgreSQL / Azure SQL", "source of truth")
    items = [("search", 10, "Search index", "Azure AI Search"), ("cache", 200, "Key-value cache", "Azure Managed Redis"),
             ("ts", 390, "Time-series", "Azure Data Explorer"), ("col", 580, "Columnar", "Fabric, ClickHouse")]
    for key, x, title, sub in items:
        d.box(key, x, 160, 170, 56, title, sub)
        d.arrow("pg", key, "", "soft", sides=("b", "t"), via=[(380, 130), (x + 85, 130)])
    d.box("vec", 10, 250, 230, 56, "Vector index", "pgvector, Azure AI Search", "hot")
    d.box("graph", 265, 250, 230, 56, "Graph walk", "recursive SQL, Gremlin")
    d.box("blob", 520, 250, 230, 56, "Object storage", "Azure Blob: recordings")
    d.text(10, 322, "Derived stores can be rebuilt from the source of truth. Add one only for a question it clearly answers better.")
    return d


def m14() -> Diagram:
    d = Diagram(300, "Three ways to store and find data")
    d.group(10, 14, 240, 270, "Log + hash index (this lab)")
    d.box("hash", 30, 50, 200, 50, "In memory: key -> offset", "every key in RAM")
    d.box("log", 30, 150, 200, 56, "Append-only file", "a=1 | b=2 | a=3 | b=deleted", "hot")
    d.arrow("hash", "log", "one seek", sides=("b", "t"), label_xy=(170, 132))
    d.text(30, 240, "Fast writes and point reads.", "dg-s")
    d.text(30, 258, "No ranges. Compaction drops garbage.", "dg-s")
    d.group(260, 14, 240, 270, "B-tree (Postgres, SQL Server)")
    d.box("root", 330, 50, 100, 40, "root page", "")
    d.box("l1", 275, 130, 100, 40, "page a-m", "")
    d.box("l2", 385, 130, 100, 40, "page n-z", "")
    d.arrow("root", "l1", "", sides=("b", "t"))
    d.arrow("root", "l2", "", sides=("b", "t"))
    d.box("wal", 280, 195, 200, 40, "write-ahead log first", "")
    d.text(280, 258, "Good reads, ranges, transactions.", "dg-s")
    d.group(510, 14, 240, 270, "LSM tree (RocksDB, Cassandra)")
    d.box("mem", 530, 50, 200, 40, "memtable (sorted, RAM)", "")
    d.box("sst1", 530, 110, 200, 36, "SSTable, newest", "")
    d.box("sst2", 530, 156, 200, 36, "SSTable, older", "")
    d.arrow("mem", "sst1", "flush", sides=("b", "t"), label_xy=(700, 104))
    d.box("merge", 530, 202, 200, 36, "compaction merges", "", "hot")
    d.text(530, 258, "Huge writes; reads check files.", "dg-s")
    return d


def m15() -> Diagram:
    d = Diagram(300, "Two requests, one balance; and replicas that lag behind the primary")
    d.box("a", 10, 30, 150, 44, "Request A", "reads 1,000")
    d.box("b", 10, 100, 150, 44, "Request B", "reads 1,000")
    d.store("w", 210, 40, 150, 90, "wallets", "balance")
    d.arrow("a", "w", "writes 990", "bad", label_xy=(185, 46))
    d.arrow("b", "w", "writes 990", "bad", label_xy=(185, 136))
    d.text(10, 180, "Fix: UPDATE ... SET balance = balance - 10", "dg-lb")
    d.text(10, 198, "WHERE balance >= 10, then check rows changed.", "dg-lb")
    d.store("p", 430, 30, 130, 70, "Primary", "LSN 120")
    d.store("r1", 600, 20, 150, 60, "Replica near", "applied 117")
    d.store("r2", 600, 110, 150, 60, "Replica far", "applied 80")
    d.arrow("p", "r1", "", "soft")
    d.arrow("p", "r2", "", "soft", sides=("r", "l"), via=[(580, 65), (580, 140)])
    d.box("router", 430, 190, 320, 56, "Router: session wrote LSN 118", "replicas behind 118 -> read the primary", "hot")
    d.arrow("router", "p", "", sides=("t", "b"))
    d.text(430, 282, "Fresh enough for this session, or the primary.", "dg-s")
    return d


def m16() -> Diagram:
    d = Diagram(300, "Embed what is read together and bounded; reference the rest")
    d.box("tenant", 10, 30, 230, 110, "tenant document", "")
    d.text(28, 80, "settings.features: [...]", "dg-l")
    d.text(28, 100, "settings.business_hours: {...}", "dg-l")
    d.text(28, 120, "settings.sso (only some)", "dg-l")
    d.box("call", 270, 30, 230, 110, "call document", "", "hot")
    d.text(288, 80, "tenant: \"tenant-007\"  (reference)", "dg-l")
    d.text(288, 100, "events: last 50  (embedded)", "dg-l")
    d.text(288, 120, "recording: blob path", "dg-l")
    d.arrow("call", "tenant", "", "soft", sides=("l", "r"))
    d.box("bucket", 530, 30, 220, 110, "samples, one per minute", "")
    d.text(548, 80, "count, sum_jitter", "dg-l")
    d.text(548, 100, "samples: [60 readings]", "dg-l")
    d.arrow("bucket", "call", "", "soft", sides=("l", "r"))
    d.box("scan", 10, 190, 360, 50, "no index: COLLSCAN of 20,000", "then sort in memory")
    d.box("ix", 390, 190, 360, 50, "index (tenant, created_at): IXSCAN", "stops after 20", "hot")
    d.arrow("scan", "ix", "add index")
    d.text(10, 282, "MongoDB Atlas on Azure, or Azure Cosmos DB for MongoDB: same drivers, check feature support.")
    return d


def m17() -> Diagram:
    d = Diagram(300, "A cache in front of the database; a queue behind it")
    d.box("app", 10, 40, 130, 60, "CallHub", "every call")
    d.box("cache", 190, 20, 170, 56, "Cache (Redis)", "TTL + jitter", "hot")
    d.store("db", 190, 110, 170, 70, "Database", "20 ms per query")
    d.arrow("app", "cache", "1. look here", label_xy=(165, 36))
    d.arrow("app", "db", "2. on a miss, once", sides=("b", "l"), via=[(75, 145)], label_xy=(118, 166))
    d.box("q", 430, 30, 170, 56, "Queue (Service Bus)", "peek-lock, retries")
    d.box("w", 640, 30, 110, 56, "Workers", "idempotent")
    d.box("dlq", 430, 120, 170, 50, "Dead-letter queue", "for a human", "hot")
    d.arrow("app", "q", "jobs", sides=("t", "t"), via=[(75, 10), (515, 10)], label_xy=(300, 6))
    d.arrow("q", "w")
    d.arrow("q", "dlq", "too many failures", "bad", sides=("b", "t"), label_xy=(570, 110))
    d.box("log", 430, 210, 320, 56, "Log (Event Hubs): call events", "billing, analytics, audit read independently")
    d.text(10, 262, "Stampede: 50 cold requests -> 1 query.", "dg-lb")
    d.text(10, 282, "Queue: 495 of 500 done once; 5 poison parked.", "dg-s")
    return d


def m18() -> Diagram:
    d = Diagram(300, "Five attacks, and the layer that stops each one")
    rows = [("x' OR 1=1 --", "parameterized query", "search"), ("/recordings/2", "AND tenant = ?", "lookup"),
            ("stolen backup", "salted, slow hash", "storage"), ("alg: none", "server picks HS256", "tokens"),
            ("10,000 guesses", "token bucket", "sign-in")]
    for i, (attack, fix, where) in enumerate(rows):
        y = 20 + i * 52
        d.box(f"a{i}", 10, y, 200, 40, attack, "", "hot")
        d.box(f"f{i}", 300, y, 220, 40, fix, "")
        d.arrow(f"a{i}", f"f{i}", "blocked by", label_xy=(255, y + 14))
        d.text(540, y + 25, where, "dg-s")
    d.text(10, 290, "Azure layers: Entra ID, Key Vault + managed identity, API Management, Front Door WAF.")
    return d


def m19() -> Diagram:
    d = Diagram(300, "Drain on SIGTERM; release a little traffic at a time")
    steps = [("SIGTERM", "from the platform"), ("not ready", "/healthz 503"), ("finish", "requests in flight"), ("exit 0", "before SIGKILL")]
    for i, (title, sub) in enumerate(steps):
        d.box(f"s{i}", 10 + i * 180, 30, 160, 56, title, sub, "hot" if i == 0 else "box")
        if i:
            d.arrow(f"s{i - 1}", f"s{i}")
    for i, pct in enumerate([5, 25, 50, 100]):
        x = 10 + i * 180
        d.text(x, 150, f"v2 at {pct}%", "dg-t")
        d.bar(x, 160, 1.6 * pct, 18, "dg-barhot")
        d.bar(x + 1.6 * pct, 160, 1.6 * (100 - pct), 18, "dg-bar3")
    d.text(10, 220, "Each step is gated on v2's error rate. Too high: v2 back to 0%, a weight change, not a redeploy.", "dg-s")
    d.text(10, 245, "Broken v2: 230 customer errors with a big bang, 2 with the canary.", "dg-lb")
    d.text(10, 270, "Azure Container Apps: revisions, traffic weights and probes do this for you.", "dg-s")
    return d


def m20() -> Diagram:
    d = Diagram(300, "Uneven packets in, one 20 ms frame out every 20 ms")
    d.text(10, 45, "sent", "dg-t")
    d.text(10, 95, "arrived", "dg-t")
    d.text(10, 145, "played", "dg-t")
    arrive = [8, 30, 22, 70, None, 95, 120, 118]
    for i, a in enumerate(arrive):
        x = 90 + i * 70
        d.bar(x, 32, 40, 18, "dg-bar3")
        if a is None:
            d.text(x + 6, 96, "lost", "dg-lb")
            d.bar(x, 132, 40, 18, "dg-barhot")
        else:
            d.bar(x + a * 0.4, 82, 40, 18, "dg-bar3" if a < 100 else "dg-barhot")
            d.bar(x, 132, 40, 18, "dg-bar3" if a < 100 else "dg-barhot")
    d.text(10, 200, "The buffer waits a fixed delay, then plays in order. Lost or too late: a concealed frame, not silence.", "dg-s")
    d.text(10, 225, "Best delay: 40 ms on a LAN, 80 on broadband, 120 on busy Wi-Fi, 200 on 4G.", "dg-lb")
    d.text(10, 250, "SIP sets the call up, SDP picks codecs, RTP carries 50 packets a second over UDP.", "dg-s")
    d.text(10, 275, "G.711: 80 kbps each way on the wire. Opus at 24 kbps: 40.", "dg-s")
    return d


DIAGRAMS = {
    "docs/architecture/callhub.svg": overview,
    "modules/01-api-design/diagram.svg": m01,
    "modules/02-modular-monolith/diagram.svg": m02,
    "modules/03-latency/diagram.svg": m03,
    "modules/04-postgres-performance/diagram.svg": m04,
    "modules/05-slos/diagram.svg": m05,
    "modules/06-chaos/diagram.svg": m06,
    "modules/07-incidents/diagram.svg": m07,
    "modules/08-live-migrations/diagram.svg": m08,
    "modules/09-capacity/diagram.svg": m09,
    "modules/10-boring-stack/diagram.svg": m10,
    "modules/11-cloud-costs/diagram.svg": m11,
    "modules/12-tailscale/diagram.svg": m12,
    "modules/13-databases/diagram.svg": m13,
    "modules/14-storage-engine/diagram.svg": m14,
    "modules/15-transactions/diagram.svg": m15,
    "modules/16-documents/diagram.svg": m16,
    "modules/17-cache-queue/diagram.svg": m17,
    "modules/18-security/diagram.svg": m18,
    "modules/19-deploys/diagram.svg": m19,
    "modules/20-voice/diagram.svg": m20,
}


def main() -> None:
    for rel, fn in DIAGRAMS.items():
        path = ROOT / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(fn().svg())
        print(f"wrote {rel}")
    for warning in WARNINGS:
        print("WARNING", warning)
    if WARNINGS:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

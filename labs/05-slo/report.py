#!/usr/bin/env python3
"""Read CallHub's access log, compute SLIs with your slo.py, and draw a reliability report.

Usage:
  python3 labs/05-slo/report.py                          # last 30 days of var/logs/access.jsonl
  python3 labs/05-slo/report.py --slo 0.995 --latency-ms 250
  python3 labs/05-slo/report.py --time-scale 0.0166667   # treat 1 minute of log as 1 hour (lab mode)

Writes results/05-slo-report.html. Open it in a browser.
"""

from __future__ import annotations

import argparse
import html
import json
import sqlite3
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import slo  # noqa: E402


def load_events(path: Path) -> list[dict]:
    events = []
    with open(path) as handle:
        for line in handle:
            line = line.strip()
            if line:
                event = json.loads(line)
                event["t"] = slo.parse_ts(event["ts"])
                events.append(event)
    return events


def load_deliveries(db_path: Path) -> list[dict]:
    if not db_path.exists():
        return []
    conn = sqlite3.connect(db_path)
    try:
        rows = conn.execute("SELECT created_at, delivered_at FROM webhook_deliveries").fetchall()
    except sqlite3.OperationalError:
        return []
    finally:
        conn.close()
    return [{"created_at": c, "delivered_at": d} for c, d in rows]


def pct(x: float) -> str:
    return f"{x * 100:.3f}%"


def render(report: dict) -> str:
    budget = report["budget"]
    used = max(0.0, min(budget["consumed"], 1.0))
    over = budget["consumed"] > 1
    rows = "".join(
        f"<tr><td>{html.escape(name)}</td><td>{rate:.2f}x</td><td><div class=bar><i style='width:{min(rate / 20, 1) * 100:.1f}%'></i></div></td></tr>"
        for name, rate in report["burn"].items()
    )
    routes = "".join(
        f"<tr><td>{html.escape(r)}</td><td>{n}</td><td>{b}</td><td>{pct(1 - b / n) if n else '-'}</td></tr>"
        for r, (n, b) in report["routes"].items()
    )
    codes = ", ".join(f"{html.escape(str(c))}: {n}" for c, n in report["codes"].most_common(8)) or "none"
    alerts = "".join(f"<li class=fire>{html.escape(a)}</li>" for a in report["alerts"]) or "<li>No alert rule is firing.</li>"
    delivery = report.get("delivery")
    delivery_html = (f"<p><b>{pct(delivery[0] / delivery[1])}</b> of {delivery[1]} webhook deliveries arrived within 60 s.</p>"
                     if delivery and delivery[1] else "<p>No webhook deliveries to measure yet.</p>")
    return f"""<!DOCTYPE html><html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>CallHub reliability report</title><style>
:root{{color-scheme:light dark;--bg:light-dark(#fff,#0f1115);--ink:light-dark(#14161a,#e8eaee);--mute:light-dark(#5c6370,#9aa2ae);--line:light-dark(#e3e6ea,#262a31);--good:#1a7f37;--bad:#cf222e;--warn:#bf8700}}
body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}}
main{{max-width:960px;margin:auto;padding:32px 20px}}h1{{font-size:32px;line-height:1.1;margin:0 0 4px}}p.sub{{color:var(--mute);margin:0 0 28px}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px;margin-bottom:28px}}
.kpi{{border:1px solid var(--line);border-radius:10px;padding:16px}}.kpi b{{display:block;font-size:28px}}.kpi span{{color:var(--mute);font-size:14px}}
.bar{{height:10px;background:var(--line);border-radius:5px;overflow:hidden}}.bar i{{display:block;height:100%;background:var(--warn)}}
.budget i{{background:{'var(--bad)' if over else 'var(--good)'}}}
table{{width:100%;border-collapse:collapse;margin:8px 0 28px}}td,th{{text-align:left;padding:8px;border-bottom:1px solid var(--line)}}th{{color:var(--mute);font-weight:500}}
li.fire{{color:var(--bad);font-weight:600}}h2{{font-size:20px;margin:24px 0 8px}}.scroll{{overflow-x:auto}}
</style></head><body><main>
<h1>{'Error budget overspent' if over else 'Within error budget'}</h1>
<p class=sub>{report['events']} API requests from {html.escape(report['first'])} to {html.escape(report['last'])}. SLO {pct(report['slo'])} available, latency target {report['latency_ms']} ms.</p>
<div class=kpis>
<div class=kpi><span>Availability</span><b>{pct(report['availability'])}</b><span>{report['good']} good of {report['total']}</span></div>
<div class=kpi><span>Within {report['latency_ms']} ms</span><b>{pct(report['fast_share'])}</b><span>{report['fast']} of {report['total']}</span></div>
<div class=kpi><span>Error budget used</span><b>{budget['consumed'] * 100:.1f}%</b><div class="bar budget"><i style="width:{used * 100:.1f}%"></i></div></div>
</div>
<h2>Alerts</h2><ul>{alerts}</ul>
<h2>Burn rate by window</h2><div class=scroll><table><tr><th>Window</th><th>Burn</th><th>1x means exactly on budget</th></tr>{rows}</table></div>
<h2>By route</h2><div class=scroll><table><tr><th>Route</th><th>Requests</th><th>Server errors</th><th>Availability</th></tr>{routes}</table></div>
<h2>Webhook delivery</h2>{delivery_html}
<p class=sub>Top error codes: {codes}</p>
</main></body></html>"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", default=str(ROOT / "var" / "logs" / "access.jsonl"))
    parser.add_argument("--db", default=str(ROOT / "var" / "callhub.db"))
    parser.add_argument("--slo", type=float, default=0.995)
    parser.add_argument("--latency-ms", type=float, default=250)
    parser.add_argument("--time-scale", type=float, default=1.0)
    parser.add_argument("--out", default=str(ROOT / "results" / "05-slo-report.html"))
    args = parser.parse_args()

    events = [e for e in load_events(Path(args.log)) if slo.counts_for_sli(e)]
    if not events:
        print("No API requests in the log yet. Run CallHub and ./lab load first.")
        return 1
    now = max(e["t"] for e in events)
    good, total = slo.availability(events)
    fast, _ = slo.latency(events, args.latency_ms)
    burn = {}
    for name, long_s, short_s, threshold, _action in slo.ALERT_RULES:
        for label, seconds in ((f"{name} (long)", long_s), (f"{name} (short)", short_s)):
            window = [e for e in events if now - seconds * args.time_scale < e["t"] <= now]
            g, t = slo.availability(window)
            burn[label] = slo.burn_rate(args.slo, g, t)
    routes: dict[str, list[int]] = {}
    for e in events:
        entry = routes.setdefault(e["route"], [0, 0])
        entry[0] += 1
        entry[1] += 0 if slo.is_good(e) else 1
    deliveries = load_deliveries(Path(args.db))
    try:
        delivery = slo.delivery_sli(deliveries, 60, time.time()) if deliveries else None
    except NotImplementedError:
        delivery = None
    report = {
        "slo": args.slo, "latency_ms": args.latency_ms, "events": len(events),
        "first": min(e["ts"] for e in events), "last": max(e["ts"] for e in events),
        "good": good, "total": total, "availability": good / total, "fast": fast, "fast_share": fast / total,
        "budget": slo.error_budget(args.slo, good, total), "burn": burn,
        "alerts": slo.firing_alerts(events, now, args.slo, args.time_scale),
        "routes": dict(sorted(routes.items())), "codes": Counter(e.get("error_code") for e in events if e.get("error_code")),
        "delivery": delivery,
    }
    print(f"availability {pct(report['availability'])}  ({good}/{total}),  within {args.latency_ms:g} ms: {pct(report['fast_share'])}")
    print(f"error budget used: {report['budget']['consumed'] * 100:.1f}%")
    for label, rate in burn.items():
        print(f"  burn {label:32} {rate:6.2f}x")
    print("alerts firing: " + (", ".join(report["alerts"]) or "none"))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(report))
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Build workshop/index.html: the whole course as one self-contained web page.

Run:  ./lab workshop     (after editing anything in modules/)
The page works offline. Opened from a file, it still works; fonts fall back to system fonts.
"""

from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from markdown import Renderer  # noqa: E402

GITHUB = "https://github.com/treez250/systems-engineering-lab/blob/main/"

MODULES = [
    ("00", "00-git", "Git: save every project, one module at a time", "Pro Git", "",
     "Your first branch, commit and pull request", "Do this one first"),
    ("01", "01-api-design", "API design that survives retries", "Stripe", "4 to 6 hours",
     "Idempotency keys, date-based versions", "20 racing retries, 1 call"),
    ("02", "02-modular-monolith", "A modular monolith with enforced boundaries", "Shopify", "3 to 5 hours",
     "An import checker, events instead of a cycle", "2 violations found, 0 left"),
    ("03", "03-latency", "Latency: measure before you guess", "Jeff Dean", "3 to 5 hours",
     "Percentiles, a benchmark, one justified fix", "649 us to 106 us"),
    ("04", "04-postgres-performance", "Postgres performance: plans, indexes and their price", "Figma", "4 to 6 hours",
     "Four indexes for five queries, keyset paging", "5,648 pages to 25"),
    ("05", "05-slos", "SLOs, error budgets and alerts worth waking up for", "Google SRE", "3 to 5 hours",
     "An SLO calculator, burn-rate alerts, a report", "Pages only when it matters"),
    ("06", "06-chaos", "Chaos engineering: break it on purpose", "Netflix", "5 to 7 hours",
     "Timeouts, jittered retries, a circuit breaker", "4 failing experiments pass"),
    ("07", "07-incidents", "Incidents: diagnose with evidence, write it up without blame", "Cloudflare", "4 to 6 hours",
     "A live outage, its postmortem, config validation", "p99 25 ms to 4 s, then refused"),
    ("08", "08-live-migrations", "Live migrations without stopping writes", "Discord", "4 to 6 hours",
     "Expand and contract with a resumable backfill", "200,000 rows, 0 failed writes"),
    ("09", "09-capacity", "Capacity and backpressure", "WhatsApp", "4 to 5 hours",
     "A bounded queue with honest 429s", "p99 held near 520 ms at 2x"),
    ("10", "10-boring-stack", "A boring stack you can run, explain and restore", "Zerodha", "3 to 5 hours",
     "Verified backups and a timed restore drill", "A damaged backup is refused"),
    ("11", "11-cloud-costs", "Cloud, rented or owned: when the answer flips", "37signals", "3 to 4 hours",
     "A cost model and a decision memo", "Flips near 20,000 peak req/s"),
    ("12", "12-tailscale", "Reaching any device: NAT traversal and identity-based access", "Tailscale", "",
     "Relay first, then a direct path through two NATs", "Direct in 384 ms, relay as fallback"),
    ("13", "13-databases", "Choosing a database: the right store for each question", "Designing Data-Intensive Applications", "",
     "Search, graph, rollup, cache and vector stores, measured", "Keyword search finds 40%; vectors find the rest"),
    ('14', '14-storage-engine', 'Inside a database: logs, indexes, B-trees and LSM trees', 'Designing Data-Intensive Applications, Bitcask', "",
     'A crash-safe key-value store with compaction; an SSTable', 'Survives a torn write; compaction 3.84 MB to 2.29 MB'),
    ('15', '15-transactions', 'Transactions, isolation and replicas: when two things happen at once', 'Designing Data-Intensive Applications, PostgreSQL docs', "",
     'No overspending under 20 concurrent requests; replica reads that never go stale; write skew on PostgreSQL', '4,740 free credits to 0; 4,906 stale reads to 0'),
    ('16', '16-documents', 'Document databases: MongoDB, Cosmos DB and modeling documents', 'MongoDB schema patterns, Azure Cosmos DB docs', "",
     'Validation, compound and TTL indexes, aggregation, bounded arrays on real MongoDB; Atlas or Cosmos DB stage', 'COLLSCAN of 20,000 to an index walk of 20'),
    ('17', '17-cache-queue', 'Caching and queues: protect the database, never lose a job', 'Azure Architecture Center patterns, Kafka and Event Hubs', "",
     'A cache with jitter and single flight; a peek-lock queue with dead-lettering; a replayable log', 'Stampede 50 queries to 1; 495 of 500 jobs done once despite crashes'),
    ('18', '18-security', 'Security basics: break it, then fix it', 'OWASP Top 10 and API Security Top 10', "",
     'Fixes for injection, cross-tenant access, password storage, forged tokens and brute force; a secret scanner', '0 of 5 attacks blocked to 5 of 5'),
    ('19', '19-deploys', 'Containers and deploys: ship without dropping calls', 'Azure Container Apps and Kubernetes docs', "",
     'Graceful shutdown on SIGTERM; a gated canary with rollback; a production Dockerfile', 'Broken release: 230 customer errors to 2'),
    ('20', '20-voice', 'Real-time voice: SIP, RTP, jitter and codecs', 'RFC 3261, RFC 3550, the E-model, WebRTC', "",
     'A jitter buffer, RFC 3550 jitter, and an adaptive buffer', 'Best delay: 40 ms on a LAN, 200 on 4G'),
]
sys.path.insert(0, str(ROOT / "tools"))
import timing  # noqa: E402
TIMES = timing.load()
LADDER = json.loads((ROOT / "modules" / "ladder.json").read_text())["reps"]
WARMUP = {k: sum(LADDER[j]["min"] for j in sorted(LADDER) if j < k) for k in LADDER}
MODULES = [(k, slug, title, by, timing.about(timing.total(TIMES[k])), build, proof) for k, slug, title, by, _h, build, proof in MODULES]
DOCS = [("README.md", "", "Study"), ("warmup.md", "-warmup", "Warm-up"), ("lab.md", "-lab", "Lab"), ("review.md", "-review", "Review"), ("solution.md", "-solution", "Solution")]
SLUG_TO_KEY = {slug: key for key, slug, *_ in MODULES}


def svg_inline(path: Path) -> str:
    svg = path.read_text()
    svg = re.sub(r"<style>.*?</style>", "", svg, flags=re.S)  # the page's CSS styles diagrams, following its theme
    svg = re.sub(r'<svg ([^>]*?)width="760" height="(\d+)"', r'<svg \1', svg, count=1)
    return f'<figure class="diagram">{svg}</figure>'


def linker(module_dir: str):
    def link(url: str) -> str:
        if url.startswith(("http://", "https://", "#", "mailto:")):
            return url
        path = (Path("modules") / module_dir / url) if module_dir else Path(url)
        parts = []
        for part in path.as_posix().split("/"):
            if part == "..":
                parts.pop()
            elif part != ".":
                parts.append(part)
        resolved = "/".join(parts)
        m = re.match(r"^modules/([^/]+)/(README|warmup|lab|review|solution|field-guide)\.md$", resolved)
        if m and m.group(1) in SLUG_TO_KEY:
            suffix = {"README": "", "warmup": "-warmup", "lab": "-lab", "review": "-review", "solution": "-solution", "field-guide": "-guide"}[m.group(2)]
            return f"#m{SLUG_TO_KEY[m.group(1)]}{suffix}"
        return GITHUB + resolved
    return link


def module_docs(slug: str) -> list[tuple[str, str, str]]:
    docs = list(DOCS)
    if (ROOT / "modules" / slug / "field-guide.md").exists():
        docs.insert(1, ("field-guide.md", "-guide", "Field guide"))
    return docs


def render_module(key: str, slug: str) -> dict[str, str]:
    folder = ROOT / "modules" / slug
    out = {}
    for filename, suffix, _label in module_docs(slug):
        counter = {"n": 0}

        def checkbox(text: str, _suffix=suffix) -> str:
            counter["n"] += 1
            box_id = f"m{key}{_suffix or '-study'}-c{counter['n']}"
            return (f'<label class="task"><input type="checkbox" id="{box_id}" data-module="{key}">'
                    f'<span>{renderer_inline(text, slug)}</span></label>')

        def image(src: str, alt: str) -> str:
            target = (folder / src).resolve()
            if target.suffix == ".svg" and target.exists():
                return svg_inline(target)
            return f'<p>[image: {html.escape(alt)}]</p>'

        renderer = Renderer(linker(slug), image, checkbox)
        text = (folder / filename).read_text()
        if filename == "README.md":  # the page header already shows these two lines
            text = re.sub(r"\n(Inspired by [^\n]*\n)(Time: [^\n]*\n)", "\n", text, count=1)
        out[suffix] = renderer.render(text)
    return out


def renderer_inline(text: str, slug: str) -> str:
    from markdown import inline
    return inline(text, linker(slug))


CSS = r"""
:root{color-scheme:light dark;--bg:light-dark(#f4f6fb,#070f26);--panel:light-dark(#ffffff,#0d1838);--ink:light-dark(#0b1f4b,#e8ecf7);
--mute:light-dark(#4a5573,#a3aecb);--line:light-dark(#dde3f0,#1f2b52);--band:light-dark(#0b1f4b,#0a1638);--bandink:#ffffff;
--accent:light-dark(#e0115f,#ff4f8b);--soft:light-dark(#fde7ef,#33102c);--code:light-dark(#0b1f4b,#050b1d);--codeink:#e6ebf7;
--good:light-dark(#1a7f37,#4ac26b);--warn:light-dark(#9a6700,#d4a72c)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}html{scroll-padding-top:72px}
body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.6 "Red Hat Text",system-ui,-apple-system,"Segoe UI",sans-serif;overflow-x:clip}
h1,h2,h3,h4{font-family:"Red Hat Display",system-ui,sans-serif;line-height:1.15;margin:1.6em 0 .5em}
h1{font-size:clamp(32px,4.4vw,48px);line-height:1.05;margin:0 0 12px}h2{font-size:26px}h3{font-size:20px}h4{font-size:17px}
a{color:var(--accent);text-underline-offset:3px}p{margin:.7em 0}
code{font:0.88em ui-monospace,SFMono-Regular,Menlo,monospace;background:var(--soft);padding:1px 5px;border-radius:5px;overflow-wrap:anywhere}
.code{position:relative;margin:14px 0}.code pre{margin:0;background:var(--code);color:var(--codeink);padding:44px 18px 16px;border-radius:12px;overflow-x:auto;font:14px/1.55 ui-monospace,SFMono-Regular,Menlo,monospace}
.code pre code{background:none;padding:0;color:inherit;font:inherit}
.copy{position:absolute;top:8px;right:8px;font:13px "Red Hat Text",system-ui,sans-serif;background:rgba(255,255,255,.12);color:#fff;border:1px solid rgba(255,255,255,.25);border-radius:8px;padding:4px 10px;cursor:pointer;min-height:32px}
.copy:focus-visible,button:focus-visible,a:focus-visible,input:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
.scroll{overflow-x:auto;margin:14px 0}table{border-collapse:collapse;width:100%;font-size:15px;background:var(--panel);border-radius:10px;overflow:hidden}
th,td{text-align:left;padding:9px 12px;border-bottom:1px solid var(--line);vertical-align:top}th{color:var(--mute);font-weight:600;background:var(--bg)}
blockquote{margin:14px 0;padding:4px 16px;border-left:3px solid var(--line);color:var(--mute)}
.callout{margin:14px 0;padding:10px 16px;border-radius:10px;background:var(--soft)}
hr{border:0;border-top:1px solid var(--line);margin:28px 0}
details{background:var(--panel);border:1px solid var(--line);border-radius:12px;margin:10px 0;padding:0 16px}
details summary{cursor:pointer;padding:14px 0;font-weight:600;list-style:none}details summary::-webkit-details-marker{display:none}
details summary::after{content:"Show answer";float:right;font-weight:400;color:var(--mute);font-size:14px}details[open] summary::after{content:"Hide"}
details[open]{border-color:var(--accent)}details>p{margin:0 0 14px}
ul.tasks{list-style:none;padding-left:0}.task{display:flex;gap:12px;align-items:flex-start;padding:10px 14px;background:var(--panel);border:1px solid var(--line);border-radius:10px;cursor:pointer}
.task input{width:22px;height:22px;margin-top:2px;accent-color:var(--accent);flex:none}.task:has(input:checked){border-color:var(--good)}.task:has(input:checked) span{color:var(--mute)}
header.top{position:sticky;top:0;z-index:5;background:var(--band);color:var(--bandink);display:flex;align-items:center;gap:16px;padding:10px max(4vw,16px);min-height:56px;flex-wrap:wrap}
header.top a{color:var(--bandink);text-decoration:none}header.top .brand{font:700 18px "Red Hat Display",system-ui,sans-serif}
header.top .pill{margin-left:auto;font-size:14px;background:rgba(255,255,255,.12);padding:4px 12px;border-radius:999px}
.band{background:var(--band);color:var(--bandink);padding:clamp(28px,5vw,64px) max(4vw,16px)}
.hero{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.25fr);gap:clamp(20px,4vw,56px);align-items:center;max-width:1240px;margin:auto}
.hero p{font-size:19px;color:#d9e0f3;max-width:34em}.hero .cta{display:inline-block;margin-top:18px;background:var(--accent);color:#fff;text-decoration:none;font-weight:600;padding:12px 22px;border-radius:10px;min-height:44px}
.hero figure{margin:0;background:#fff;border-radius:16px;padding:8px}.hero figure svg{min-width:0}
@media(max-width:860px){.hero{grid-template-columns:minmax(0,1fr)}}
.wrap{max-width:1240px;margin:auto;padding:clamp(24px,4vw,48px) max(4vw,16px)}
.steps{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:2px;background:var(--line);border-radius:14px;overflow:hidden}
.steps div{background:var(--panel);padding:18px 20px}.steps b{display:block;font:700 20px "Red Hat Display",system-ui,sans-serif;margin-bottom:4px}.steps span{color:var(--mute);font-size:15px}
@media(max-width:760px){.steps{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}}
.mods{display:grid;gap:12px;margin-top:18px}
.mod{display:grid;grid-template-columns:72px minmax(0,1.5fr) minmax(0,1fr) 150px;gap:18px;align-items:center;background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:16px 20px;text-decoration:none;color:var(--ink)}
.mod:hover{border-color:var(--accent)}.mod .n{font:700 34px "Red Hat Display",system-ui,sans-serif;color:var(--mute)}
.mod .t{font:700 19px/1.25 "Red Hat Display",system-ui,sans-serif}.mod .by{color:var(--mute);font-size:14px;margin-top:2px}
.mod .proof{font:700 17px/1.3 "Red Hat Display",system-ui,sans-serif;color:var(--accent)}.mod .build{font-size:14px;color:var(--mute)}
.bar{height:8px;background:var(--line);border-radius:4px;overflow:hidden}.bar i{display:block;height:100%;background:var(--good);width:0}
.mod .prog{font-size:13px;color:var(--mute)}
@media(max-width:860px){.mod{grid-template-columns:56px minmax(0,1fr)}.mod .side,.mod .pg{grid-column:2}}
.view{display:none}.view.on{display:block}
.mhead .meta{color:#c9d2ec;font-size:16px}.mhead .kicker{color:#c9d2ec;font-size:16px;margin-bottom:6px}
.tabs{display:flex;gap:6px;flex-wrap:wrap;margin-top:22px}.tabs a{color:#fff;text-decoration:none;padding:9px 16px;border-radius:999px;background:rgba(255,255,255,.1);min-height:40px;font-weight:600}
.tabs a.on{background:#fff;color:#0b1f4b}
.layout{display:grid;grid-template-columns:minmax(0,1fr) 280px;gap:40px;max-width:1240px;margin:auto;padding:24px max(4vw,16px) 64px}
.doc{max-width:760px}.doc>h1:first-child{display:none}
aside{position:sticky;top:76px;align-self:start;font-size:15px}aside h4{margin:0 0 8px;color:var(--mute);font-weight:600}
aside a{display:flex;gap:10px;padding:7px 10px;border-radius:8px;text-decoration:none;color:var(--ink)}aside a.on{background:var(--soft)}aside a span:first-child{color:var(--mute);width:22px;flex:none}
aside .done{color:var(--good)}
@media(max-width:1100px){.layout{grid-template-columns:minmax(0,1fr)}aside{position:static;order:2}}
figure.diagram{margin:18px 0;overflow-x:auto}figure.diagram svg{width:100%;height:auto;min-width:560px;display:block}
.reveal{background:var(--panel);border:1px dashed var(--accent);border-radius:14px;padding:22px;text-align:center}
.reveal button,.widget button{font:600 16px "Red Hat Text",system-ui,sans-serif;background:var(--accent);color:#fff;border:0;border-radius:10px;padding:11px 20px;min-height:44px;cursor:pointer}
.widget{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:20px;margin:20px 0}
.widget h4{margin:0 0 12px}.widget .row{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px}
.widget label{display:grid;gap:4px;font-size:14px;color:var(--mute)}
.widget input{font:16px "Red Hat Text",system-ui,sans-serif;padding:9px 10px;border:1px solid var(--line);border-radius:8px;background:var(--bg);color:var(--ink);min-height:44px}
.widget .big{font:700 40px/1.1 "Red Hat Display",system-ui,sans-serif;color:var(--accent);margin:14px 0 4px}
.widget .bars div{display:grid;grid-template-columns:110px minmax(0,1fr) 70px;gap:10px;align-items:center;font-size:14px;margin:6px 0}
.widget .bars i{display:block;height:14px;background:var(--accent);border-radius:3px}
footer{border-top:1px solid var(--line);color:var(--mute);font-size:14px}
.dg-bg{fill:var(--panel);stroke:var(--line)}.dg-t{font:600 13px "Red Hat Text",system-ui,sans-serif;fill:var(--ink)}
.dg-s{font:12px "Red Hat Text",system-ui,sans-serif;fill:var(--mute)}.dg-g{font:600 12px "Red Hat Text",system-ui,sans-serif;fill:var(--mute)}
.dg-box{fill:var(--panel);stroke:var(--ink);stroke-width:1.5}.dg-ext{fill:var(--bg);stroke:var(--mute);stroke-width:1.2;stroke-dasharray:5 4}
.dg-hot{fill:var(--soft);stroke:var(--accent);stroke-width:2}.dg-grp{fill:var(--bg);stroke:var(--line)}
.dg-line{stroke:var(--ink);stroke-width:1.5;fill:none}.dg-bad{stroke:var(--accent);stroke-width:1.8;fill:none;stroke-dasharray:6 4}
.dg-soft{stroke:var(--mute);stroke-width:1.3;fill:none;stroke-dasharray:4 4}.dg-ah{fill:var(--ink)}.dg-ahb{fill:var(--accent)}.dg-ahs{fill:var(--mute)}
.dg-l{font:12px "Red Hat Text",system-ui,sans-serif;fill:var(--ink)}.dg-lb{font:600 12px "Red Hat Text",system-ui,sans-serif;fill:var(--accent)}
.dg-bar{fill:var(--ink)}.dg-bar2{fill:light-dark(#5b6f9e,#6d7fb0)}.dg-bar3{fill:light-dark(#a9b6d6,#3d4c78)}.dg-barhot{fill:var(--accent)}
.hero figure .dg-bg{fill:#fff;stroke:#fff}.hero figure .dg-t,.hero figure .dg-l{fill:#0b1f4b}.hero figure .dg-s,.hero figure .dg-g{fill:#4a5573}
.hero figure .dg-box{fill:#fff;stroke:#0b1f4b}.hero figure .dg-ext,.hero figure .dg-grp{fill:#f4f6fb;stroke:#c9d1e6}.hero figure .dg-line{stroke:#0b1f4b}.hero figure .dg-ah{fill:#0b1f4b}
.hero figure .dg-soft{stroke:#7c88a8}.hero figure .dg-ahs{fill:#7c88a8}
@media(prefers-reduced-motion:no-preference){.mod,.tabs a{transition:border-color .15s,background .15s}}
@media(max-width:600px){table{font-size:13px}.stack thead{display:none}.stack tr{display:grid;padding-block:10px}.stack td{display:flow-root;border:0;padding:3px 12px;padding-inline-start:8.5em;text-align:start}.stack td::before{content:attr(data-l);float:inline-start;width:7.5em;margin-inline-start:-8em;white-space:normal;color:var(--mute)}.stack td:empty{display:none}}
"""

JS = r"""
{
const KEY = "sel-progress-v1";
let saved = {};
try { saved = JSON.parse(localStorage.getItem(KEY) || "{}"); } catch (e) { saved = {}; }
const save = () => { try { localStorage.setItem(KEY, JSON.stringify(saved)); } catch (e) {} };
const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));

for (const box of $$('input[type=checkbox][data-module]')) {
  box.checked = !!saved[box.id];
  box.addEventListener("change", () => { saved[box.id] = box.checked; if (!box.checked) delete saved[box.id]; save(); progress(); });
}

function progress() {
  let done = 0;
  for (const card of $$("[data-progress]")) {
    const key = card.dataset.progress;
    const boxes = $$(`input[data-module="${key}"]`);
    const ticked = boxes.filter(b => b.checked).length;
    const pct = boxes.length ? Math.round(ticked / boxes.length * 100) : 0;
    const bar = card.querySelector(".bar i"); if (bar) bar.style.width = pct + "%";
    const label = card.querySelector(".prog"); if (label) label.textContent = `${ticked} of ${boxes.length} lab steps`;
    if (card.tagName === "A" && card.closest("aside")) card.classList.toggle("done", boxes.length > 0 && ticked === boxes.length);
  }
  for (const key of MODULE_KEYS) {
    const boxes = $$(`input[data-module="${key}"]`);
    if (boxes.length && boxes.every(b => b.checked)) done++;
  }
  const pill = document.getElementById("done-pill");
  if (pill) pill.textContent = `${done} of ${MODULE_KEYS.length} modules done`;
}

function route() {
  const hash = location.hash.replace("#", "") || "home";
  const m = hash.match(/^m(\d\d)(-(lab|review|solution|guide))?$/);
  for (const v of $$(".view")) v.classList.remove("on");
  if (!m) { document.getElementById("home").classList.add("on"); document.title = "Systems engineering lab"; return; }
  const key = m[1], tab = m[3] === "guide" ? "field-guide" : (m[3] || "study");
  const view = document.getElementById("m" + key);
  if (!view) { document.getElementById("home").classList.add("on"); return; }
  view.classList.add("on");
  for (const pane of $$(".pane", view)) pane.hidden = pane.dataset.tab !== tab;
  for (const a of $$(".tabs a", view)) a.classList.toggle("on", a.dataset.tab === tab);
  for (const a of $$("aside a", view)) a.classList.toggle("on", a.dataset.key === key);
  document.title = view.dataset.title + " | Systems engineering lab";
  window.scrollTo({top: 0, behavior: "instant"});
}
addEventListener("hashchange", route);

for (const btn of $$(".copy")) {
  btn.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(btn.nextElementSibling.innerText); btn.textContent = "Copied"; }
    catch (e) { btn.textContent = "Select and copy"; }
    setTimeout(() => btn.textContent = "Copy", 1600);
  });
}

for (const wrap of $$(".reveal")) {
  const key = "sel-solution-" + wrap.dataset.key;
  const body = wrap.nextElementSibling;
  let shown = false; try { shown = localStorage.getItem(key) === "1"; } catch (e) {}
  const apply = () => { body.hidden = !shown; wrap.hidden = shown; };
  wrap.querySelector("button").addEventListener("click", () => { shown = true; try { localStorage.setItem(key, "1"); } catch (e) {} apply(); });
  apply();
}

const fmt = (n, d = 0) => Number(n).toLocaleString(undefined, {maximumFractionDigits: d, minimumFractionDigits: d});

function budgetWidget(el) {
  el.innerHTML = `<h4>Error budget calculator</h4><div class="row">
    <label>SLO, percent<input id="eb-slo" type="number" step="0.01" min="50" max="99.999" value="99.5"></label>
    <label>Requests in the 30-day window<input id="eb-total" type="number" min="1" value="10000000"></label>
    <label>Bad requests so far<input id="eb-bad" type="number" min="0" value="30000"></label>
    <label>Days into the window<input id="eb-days" type="number" min="0.1" max="30" step="0.1" value="10"></label></div>
    <div class="big" id="eb-big"></div><div id="eb-line"></div><div class="bars" id="eb-bars"></div>`;
  const draw = () => {
    const slo = +document.getElementById("eb-slo").value / 100, total = +document.getElementById("eb-total").value;
    const bad = +document.getElementById("eb-bad").value, days = +document.getElementById("eb-days").value;
    const allowed = (1 - slo) * total, used = allowed ? bad / allowed : 0;
    const burn = days ? (bad / (total * days / 30)) / (1 - slo) : 0;
    document.getElementById("eb-big").textContent = `${fmt(used * 100, 1)}% of the budget used`;
    document.getElementById("eb-line").textContent = `${fmt(allowed)} bad requests allowed. Burning at ${fmt(burn, 2)}x, ` +
      (burn > 0 ? `the whole budget lasts about ${fmt(30 / burn, 1)} days.` : "nothing is being spent.");
    const rows = [["1x", 1], ["6x", 6], ["14.4x", 14.4], ["yours", burn]];
    document.getElementById("eb-bars").innerHTML = rows.map(([label, b]) =>
      `<div><span>${label}</span><i style="width:${Math.min(100, b / 20 * 100)}%"></i><span>${b > 0 ? fmt(30 / b, 1) + " days" : "never"}</span></div>`).join("");
  };
  el.addEventListener("input", draw); draw();
}

function fanoutWidget(el) {
  el.innerHTML = `<h4>How often is a fan-out request slow?</h4><div class="row">
    <label>Chance one backend is slow, percent<input id="fo-p" type="number" step="0.1" min="0" max="100" value="1"></label>
    <label>Backends each request waits for<input id="fo-n" type="number" min="1" max="10000" value="100"></label></div>
    <div class="big" id="fo-big"></div><div id="fo-line"></div><div class="bars" id="fo-bars"></div>`;
  const draw = () => {
    const p = +document.getElementById("fo-p").value / 100, n = Math.max(1, Math.round(+document.getElementById("fo-n").value));
    const any = 1 - Math.pow(1 - p, n);
    document.getElementById("fo-big").textContent = `${fmt(any * 100, 1)}% of requests`;
    document.getElementById("fo-line").textContent = `wait for at least one slow backend: 1 - (1 - ${fmt(p, 3)})^${n}.`;
    document.getElementById("fo-bars").innerHTML = [1, 10, 100, 1000].map(k => {
      const v = 1 - Math.pow(1 - p, k);
      return `<div><span>${k} backend${k > 1 ? "s" : ""}</span><i style="width:${v * 100}%"></i><span>${fmt(v * 100, 1)}%</span></div>`;
    }).join("");
  };
  el.addEventListener("input", draw); draw();
}

for (const w of $$(".widget")) { if (w.dataset.widget === "error-budget") budgetWidget(w); if (w.dataset.widget === "fanout") fanoutWidget(w); }
progress();
route();
}
"""

HOT = """<script type="module">const h=self.claude?.hot,$=i=>document.getElementById(i),v=e=>/checkbox|radio/.test(e.type)?e.checked:e.value,was={},t={},L=new Promise(r=>addEventListener('DOMContentLoaded',r)).then(()=>document.querySelectorAll('input,textarea,select').forEach(e=>{if(/^[cr]|-o/.test(e.type)||!/[^a-z](file|select-m.*|pass(wd|words?|code|phrase|port)?|pwd|[a-z]*(secret|token)|(api|private)[\\W_]*keys?|cc(n.*)?|(credit|debit)?card(n.*)?|cv[vc]|security[\\W_]*(code|num.*)|ssn|iban|pin(code)?|t?otp|(account|routing)[\\W_]*n(um(ber)?|o)|one-time)[^a-z]/i.test(['',e.type,e.id,e.name,e.autocomplete,e.ariaLabel,e.placeholder,e.labels?.[0]?.textContent,''].join().replace(/[A-Z]+/g,c=>' '+c)))was[e.id]=v(e)}));let n=0;for(const x of['keydown','pointerdown'])addEventListener(x,e=>e.isTrusted&&(n=0),true);addEventListener('input',e=>{t[e.target.id]=1;h?.snapshot(()=>({_:Object.keys(t).filter(i=>i in was&&$(i)).map(i=>[i,was[i],v($(i))]),n:n+1}))},true);h?.ready(async d=>{await L;if((n=d.n|0)<9)d._?.forEach(([i,a,b])=>{const e=$(i),c=e&&v(e);if(e&&was[i]===a&&c!==b)if(b===!!b)e.click();else if(e.value=b,e.value!==b)e.value=c;else for(const x of['input','change'])e.dispatchEvent(new Event(x,{bubbles:true}))})})</script>"""

STACK = """<script>new MutationObserver(()=>{for(const c of document.querySelectorAll('.stack td:not([data-l])')){let i=0,p=c;while(p=p.previousElementSibling)i+=p.colSpan;c.dataset.l=c.closest('table').rows[0].cells[i]?.textContent||''}}).observe(document,{childList:true,subtree:true})</script>"""


def build() -> str:
    e = html.escape
    nav = "".join(f'<a href="#m{k}" data-key="{k}" data-progress="{k}"><span>{int(k)}</span><span>{e(title)}</span></a>'
                  for k, _s, title, *_ in MODULES)
    cards = "".join(
        f'<a class="mod" href="#m{k}" data-progress="{k}"><div class="n">{int(k)}</div>'
        f'<div><div class="t">{e(title)}</div><div class="by">{"Read this first. " if k == "00" else "Inspired by " + e(by) + ". "}{e(hours[0].upper() + hours[1:])}.</div></div>'
        f'<div class="side"><div class="proof">{e(proof)}</div><div class="build">{e(build)}</div></div>'
        f'<div class="pg"><div class="bar"><i></i></div><div class="prog"></div></div></a>'
        for k, _s, title, by, hours, build, proof in MODULES)
    views = []
    for k, slug, title, by, hours, build_, proof in MODULES:
        docs = render_module(k, slug)
        names = {"Solution": "Fixes"} if k == "00" else {}
        docs_list = module_docs(slug)
        tabs = "".join(f'<a href="#m{k}{suffix}" data-tab="{label.lower().replace(" ", "-")}">{names.get(label, label)}</a>' for _f, suffix, label in docs_list)
        panes = []
        for _f, suffix, label in docs_list:
            body = docs[suffix]
            if label == "Solution" and k != "00":
                body = (f'<div class="reveal" data-key="{k}"><p>Spoilers. Try the lab and the challenge first.</p>'
                        f'<button type="button">Show the reference solution</button></div><div hidden>{body}</div>')
            panes.append(f'<div class="pane doc" data-tab="{label.lower().replace(" ", "-")}">{body}</div>')
        views.append(
            f'<section class="view" id="m{k}" data-title="{e(title)}">'
            f'<div class="band mhead"><div style="max-width:1240px;margin:auto"><div class="kicker">{"Start here" if k == "00" else f"Module {int(k)} of {len(MODULES) - 1}"}</div>'
            f'<h1>{e(title)}</h1><div class="meta">{"" if k == "00" else "Inspired by " + e(by) + ". "}Time: {e(hours)}{"" if k == "00" else ", plus a warm-up of " + e(timing.fmt(WARMUP[k]))}. You build: {e(build_[0].lower() + build_[1:])}.</div>'
            f'<nav class="tabs">{tabs}</nav></div></div>'
            f'<div class="layout"><div>{"".join(panes)}</div><aside><h4>Modules</h4>{nav}</aside></div></section>')
    overview = svg_inline(ROOT / "docs" / "architecture" / "callhub.svg")
    keys = json.dumps([k for k, *_ in MODULES])
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Systems engineering lab</title>
<meta name="claude:search" content="A course website for a hands-on systems engineering workshop: a Git starter plus modules on API design, module boundaries, latency, Postgres, SLOs, chaos engineering, incidents, migrations, capacity, backups, hosting costs, NAT traversal and databases. Readers move between modules and tabs, tick lab steps that are remembered in the browser, flip flashcards, try two calculators and reveal reference solutions. Dark blue bands, white panels and magenta accents, like an online textbook.">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Red+Hat+Display:wght@700&family=Red+Hat+Text:wght@400;600&display=swap" rel="stylesheet">
<style>{CSS}</style>{STACK}</head><body>
<header class="top"><a class="brand" href="#home">Systems engineering lab</a><span class="pill" id="done-pill"></span></header>
<section class="view" id="home">
<div class="band"><div class="hero"><div><h1>Systems engineering lab</h1>
<p>Hands-on modules on keeping systems correct, fast, reachable and recoverable, and on choosing the right database. In each one you read the idea, break a small call-session platform on purpose, fix it, prove the fix with numbers, and save it to Git.</p>
<a class="cta" href="#m00">Start with Git</a></div>{overview}</div></div>
<div class="wrap"><h2 style="margin-top:0">How every module works</h2>
<div class="steps"><div><b>Read</b><span>The problem as a story, the vocabulary, the mechanism, what it costs.</span></div>
<div><b>Break</b><span>Run the baseline, then trigger the failure on purpose.</span></div>
<div><b>Fix</b><span>Implement the change. The checks name each rule you must meet.</span></div>
<div><b>Prove</b><span>Measure again, explain the numbers, say what they do not prove. Then commit, push and open a pull request.</span></div></div>
<h2>The rep ladder</h2><p>Start at the beginning. Before every module you rebuild every earlier module from the untouched starter code, from memory: before module 2 you redo 0 and 1, before module 3 you redo 0, 1 and 2. Each rep says what to build, never the code, and adds a twist that changes every round, so you have to work it out instead of replaying it. Every module's <b>Warm-up</b> tab walks you through it step by step. <a href="{GITHUB}modules/LADDER.md">How the ladder works</a>.</p>
<h2>The modules</h2><p>Start with module 0 (Git), then go in order. Times are estimates for someone new to the topic; each lab also shows the time for every stage. The proofs are the reference solution's measurements on the author's laptop; yours will differ.</p>
<div class="mods">{cards}</div>
<h2>Start in one minute</h2><p>Python 3.11 or newer. Nothing to install.</p>
<div class="code"><button class="copy" type="button">Copy</button><pre><code>./lab doctor
./lab setup
./lab serve
./lab check 00</code></pre></div>
<h2>Ground rules</h2><ul><li>Every number is measured, with its machine, versions and command.</li>
<li>Every lab says what it does not prove.</li><li>CallHub uses only the Python standard library.</li>
<li>Synthetic data only. No real customers, numbers or people.</li><li>Labs clean up after themselves: <code>./lab reset</code>.</li></ul></div>
<footer class="wrap">Inspired by public engineering writing from Stripe, Shopify, Figma, Google, Netflix, Cloudflare, Discord, WhatsApp, Zerodha, 37signals and Tailscale, and by Jeff Dean's latency numbers. Not affiliated with any of them. All code, exercises and numbers are original. Lab progress is saved in this browser only.</footer>
</section>
{"".join(views)}
<script>const MODULE_KEYS = {keys};</script>
<script>{JS}</script>
{HOT}
</body></html>
"""


def main() -> int:
    out = ROOT / "workshop" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    page = build()
    out.write_text(page)
    print(f"wrote {out.relative_to(ROOT)} ({len(page.encode()) // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

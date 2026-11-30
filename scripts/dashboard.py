"""Step 4 dashboard: compare the four versions on score, tokens, speed and wrong citations.

    python scripts/dashboard.py --group G09 --split dev          # -> report/dashboard_dev.html
    python scripts/dashboard.py --group G09 --split test

Reads only what the evaluator wrote (results/*.csv, *.json manifests, traces/*.jsonl) and
recomputes every number with the harness's own `aggregate`, so the dashboard always matches
`harness.summarize`. Pure standard library: open the HTML file in any browser and take the
screenshot for the report. Mock-backend runs are labelled in red and should never be submitted.
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import statistics as st
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from harness.common import load_config  # noqa: E402
from harness.metrics import aggregate  # noqa: E402

ORDER = ["M0+A0", "M2+A0", "M0+A1", "M2+A1"]
COLORS = {"M0+A0": "#8a8f98", "M2+A0": "#2f7ed8", "M0+A1": "#e8a33d", "M2+A1": "#2a9d63"}
FAMILIES = ["T1", "T2", "T3", "T4", "T5"]


def load_runs(group: str, split: str):
    cfg = load_config()
    rdir = ROOT / cfg["paths"]["results_dir"]
    runs = defaultdict(dict)  # config -> seed -> {"rows", "manifest"}
    for fp in sorted(rdir.glob(f"{group}_*_{split}_s*.csv")):
        rows = list(csv.DictReader(open(fp, encoding="utf-8")))
        if not rows:
            continue
        man_fp = fp.with_suffix(".json")
        man = json.loads(man_fp.read_text()) if man_fp.exists() else {}
        runs[rows[0]["config"]][int(rows[0]["seed"])] = {"rows": rows, "manifest": man}
    return cfg, runs


def cite_actions(group: str, split: str, cfg) -> dict:
    """Count citation-checker actions per config from the cite_check spans."""
    out = defaultdict(Counter)
    tdir = ROOT / cfg["paths"]["traces_dir"]
    for fp in tdir.glob(f"{group}_*_{split}_s*.jsonl"):
        config = fp.name[len(group) + 1:].split("_")[0]
        for line in open(fp, encoding="utf-8"):
            try:
                sp = json.loads(line)
            except json.JSONDecodeError:
                continue
            if sp.get("name") == "cite_check":
                a = sp.get("attributes", {})
                out[config]["turns"] += 1
                out[config][a.get("action", "none")] += 1
                out[config]["dropped_cites"] += int(a.get("n_ungrounded", 0) or 0)
                out[config]["no_grounded"] += int(bool(a.get("no_grounded_citation")))
    return out


def mean_sd(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return None, None
    return st.mean(xs), (st.pstdev(xs) if len(xs) > 1 else 0.0)


def build(group: str, split: str) -> str:
    cfg, runs = load_runs(group, split)
    if not runs:
        raise SystemExit(f"No results for {group} / {split}. Run harness.evaluate first.")
    w = cfg["scoring"]["weights"]
    base = None
    if "M0+A0" in runs:
        base = st.mean(aggregate(r["rows"], w)["tokens_per_turn"] for r in runs["M0+A0"].values())
    configs = [c for c in ORDER if c in runs] + sorted(c for c in runs if c not in ORDER)
    acts = cite_actions(group, split, cfg)

    stats = {}
    for c in configs:
        seeds = runs[c]
        aggs = {s: aggregate(r["rows"], w, base) for s, r in seeds.items()}
        fam = {}
        for f in FAMILIES:
            vals = []
            for r in seeds.values():
                fr = [x for x in r["rows"] if x["family"] == f]
                if fr:
                    vals.append(st.mean(float(x["correct"] or 0) for x in fr))
            fam[f] = mean_sd(vals)
        backends = {r["manifest"].get("backend", "?") for r in seeds.values()}
        stats[c] = {
            "seeds": sorted(seeds), "backends": backends,
            **{k: mean_sd([a[k] for a in aggs.values()]) for k in
               ["score", "accuracy", "citation_f1", "abstain_f1", "memory_recall", "efficiency",
                "tokens_per_turn", "latency_p50_ms", "latency_p95_ms", "ungrounded_rate"]},
            "mem_tokens": mean_sd([st.mean(float(x["mem_tokens"] or 0) for x in r["rows"]) for r in seeds.values()]),
            "family": fam,
            "wall": mean_sd([r["manifest"].get("wall_clock_s") for r in seeds.values()]),
        }

    def bar_chart(title, key, fmt="{:.1f}", scale=None, lower_better=False):
        vals = {c: stats[c][key] for c in configs}
        vmax = scale or max((m + (s or 0)) for m, s in vals.values() if m is not None) or 1
        bw, gap, h, left, top = 70, 30, 180, 10, 22
        width = left + len(configs) * (bw + gap)
        parts = [f'<svg viewBox="0 0 {width} {h + top + 40}" width="100%" role="img" aria-label="{html.escape(title)}">']
        for i, c in enumerate(configs):
            m, s = vals[c]
            if m is None:
                continue
            x = left + i * (bw + gap)
            bh = h * m / vmax
            parts.append(f'<rect x="{x}" y="{h - bh + top}" width="{bw}" height="{bh}" rx="3" fill="{COLORS.get(c, "#999")}"/>')
            if s:  # error bar = standard deviation over seeds
                y1, y2 = h - h * (m + s) / vmax + top, h - h * max(0, m - s) / vmax + top
                cx = x + bw / 2
                parts.append(f'<line x1="{cx}" x2="{cx}" y1="{y1}" y2="{y2}" stroke="var(--ink)" stroke-width="1.5"/>'
                             f'<line x1="{cx-8}" x2="{cx+8}" y1="{y1}" y2="{y1}" stroke="var(--ink)"/>'
                             f'<line x1="{cx-8}" x2="{cx+8}" y1="{y2}" y2="{y2}" stroke="var(--ink)"/>')
            parts.append(f'<text x="{x + bw/2}" y="{h - bh + top - 6}" text-anchor="middle" class="v">{fmt.format(m)}</text>')
            parts.append(f'<text x="{x + bw/2}" y="{h + top + 22}" text-anchor="middle" class="l">{c}</text>')
        parts.append("</svg>")
        note = " (lower is better)" if lower_better else ""
        return f'<div class="card"><h3>{html.escape(title)}{note}</h3>{"".join(parts)}</div>'

    def cell(v, fmt="{:.3f}"):
        m, s = v
        if m is None:
            return "<td>–</td>"
        return f"<td>{fmt.format(m)}<span class='sd'> ± {fmt.format(s)}</span></td>"

    rows = []
    for c in configs:
        S = stats[c]
        mock = "mock" in S["backends"]
        tag = f"<span class='mock'>MOCK</span>" if mock else ""
        rows.append(
            f"<tr><th><span class='dot' style='background:{COLORS.get(c, '#999')}'></span>{c} {tag}</th>"
            + cell(S["score"], "{:.2f}") + cell(S["accuracy"]) + cell(S["citation_f1"]) + cell(S["abstain_f1"])
            + cell(S["memory_recall"]) + cell(S["efficiency"]) + cell(S["tokens_per_turn"], "{:.0f}")
            + cell(S["mem_tokens"], "{:.0f}") + cell(S["latency_p50_ms"], "{:.0f}") + cell(S["latency_p95_ms"], "{:.0f}")
            + cell(S["ungrounded_rate"]) + f"<td>{', '.join(map(str, S['seeds']))}</td></tr>")

    fam_rows = []
    for c in configs:
        fam_rows.append(f"<tr><th>{c}</th>" + "".join(cell(stats[c]["family"][f], "{:.2f}") for f in FAMILIES) + "</tr>")

    act_rows = []
    for c in configs:
        a = acts.get(c, Counter())
        t = a["turns"] or 1
        act_rows.append(f"<tr><th>{c}</th><td>{a['turns']}</td><td>{a['none']}</td><td>{a['repaired']}</td>"
                        f"<td>{a['dropped']}</td><td>{a['dropped_cites']}</td><td>{a['no_grounded']} ({100*a['no_grounded']/t:.0f}%)</td></tr>")

    any_mock = any("mock" in stats[c]["backends"] for c in configs)
    banner = ("<p class='warn'>Includes MOCK-backend runs: pipeline check only, not valid results.</p>" if any_mock else "")
    charts = "".join([
        bar_chart("Composite score (0–100)", "score", "{:.1f}", 100),
        bar_chart("Tokens per turn", "tokens_per_turn", "{:.0f}", lower_better=True),
        bar_chart("Latency p50 (ms)", "latency_p50_ms", "{:.0f}", lower_better=True),
        bar_chart("Ungrounded citation rate", "ungrounded_rate", "{:.3f}", lower_better=True),
        bar_chart("Memory recall (memory-dependent turns)", "memory_recall", "{:.2f}", 1),
        bar_chart("Citation F1", "citation_f1", "{:.2f}", 1),
    ])
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>QanoonArena {group} dashboard</title>
<style>
:root{{--bg:#f7f7f5;--card:#fff;--ink:#1f2328;--mute:#666;--line:#e3e3e0}}
@media (prefers-color-scheme: dark){{:root{{--bg:#16181c;--card:#1f2228;--ink:#e8e8e8;--mute:#9aa0a6;--line:#30343b}}}}
body{{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 system-ui,-apple-system,Segoe UI,sans-serif}}
main{{max-width:1180px;margin:0 auto;padding:20px 16px}}
h1{{font-size:22px;margin:0 0 4px}} h2{{font-size:16px;margin:26px 0 8px}} h3{{font-size:13px;margin:0 0 6px;color:var(--mute);font-weight:600}}
.sub{{color:var(--mute);margin:0 0 14px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(330px,1fr));gap:12px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px}}
svg text.v{{font-size:12px;fill:var(--ink);font-weight:600}} svg text.l{{font-size:12px;fill:var(--mute)}}
.tw{{overflow-x:auto;background:var(--card);border:1px solid var(--line);border-radius:8px}}
table{{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}}
th,td{{padding:7px 9px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}}
th:first-child{{text-align:left}} thead th{{color:var(--mute);font-weight:600;font-size:12px}}
.sd{{color:var(--mute);font-size:11px}} .dot{{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px}}
.mock{{background:#c62828;color:#fff;border-radius:3px;padding:0 4px;font-size:10px}}
.warn{{background:#c62828;color:#fff;padding:8px 10px;border-radius:6px}}
</style></head><body><main>
<h1>QanoonArena — group {group} — split <code>{split}</code></h1>
<p class="sub">Mean ± standard deviation over seeds. Recomputed from <code>results/</code> with the harness scoring
(efficiency vs. the M0+A0 baseline{f" at {base:.0f} tokens/turn" if base else ", baseline not found"}). Error bars = SD over seeds.</p>
{banner}
<div class="grid">{charts}</div>
<h2>All metrics</h2>
<div class="tw"><table><thead><tr><th>Version</th><th>Score</th><th>Accuracy</th><th>Citation F1</th><th>Abstain F1</th>
<th>Memory recall</th><th>Efficiency</th><th>Tokens/turn</th><th>Memory tokens</th><th>p50 ms</th><th>p95 ms</th><th>Ungrounded</th><th>Seeds</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>
<h2>Accuracy by question type</h2>
<div class="tw"><table><thead><tr><th>Version</th>{''.join(f'<th>{f}</th>' for f in FAMILIES)}</tr></thead><tbody>{''.join(fam_rows)}</tbody></table></div>
<h2>Citation checker (from cite_check spans; policy: repair + drop)</h2>
<div class="tw"><table><thead><tr><th>Version</th><th>Turns</th><th>Clean</th><th>Repaired</th><th>Dropped</th>
<th>Citations dropped</th><th>Answers left with no grounded citation</th></tr></thead><tbody>{''.join(act_rows)}</tbody></table></div>
</main></body></html>"""


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--group", required=True)
    p.add_argument("--split", default="dev")
    p.add_argument("--out", default=None)
    a = p.parse_args(argv)
    out = Path(a.out) if a.out else ROOT / "report" / f"dashboard_{a.split}.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build(a.group, a.split), encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
